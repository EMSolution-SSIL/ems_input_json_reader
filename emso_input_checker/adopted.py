"""Additional read-only checks for adopted input-reader corrections.

The rules operate on synthetic/public input structure. They do not execute
user expressions, open a model, or implement solver state updates.
"""
from __future__ import annotations
import math
from typing import Any

class AdoptedInputChecks:
    @staticmethod
    def _a_id(value):
        if type(value) not in (int, float) or not -(2**31) <= value <= 2**31-1:
            return None
        if type(value) is float and (not math.isfinite(value) or not value.is_integer()):
            return None
        return int(value)

    def _a_error(self, code, path, message, source):
        self.issue("error", code, path, message, source)

    def _a_obj(self, parent, key, path, source, required=False):
        if key not in parent:
            if required:self._a_error("REQUIRED", path+"."+key, "An object is required.", source)
            return None
        return self.obj(parent[key], path+"."+key if path else key, source=source)

    def _a_arr(self, parent, key, path, source, required=False):
        if key not in parent:
            if required:self._a_error("REQUIRED", path+"."+key, "An array is required.", source)
            return None
        return self.arr(parent[key], path+"."+key if path else key, source=source)

    def _a_num(self, parent, key, path, source, domain="", kind="expr", required=False, default=None):
        if key not in parent:
            if required:self._a_error("REQUIRED", path+"."+key, "A value is required.", source)
            return default
        return self._numeric(parent[key], path+"."+key, kind, domain, source, required=True)

    def _a_vec(self, parent, key, path, source, domain="", kind="expr", required=False, size=None, minimum=0):
        values=self._a_arr(parent,key,path,source,required)
        if values is None:return None
        if (size is not None and len(values)!=size) or len(values)<minimum:
            self._a_error("LENGTH",path+"."+key,"Invalid array length.",source)
        return [self._numeric(v,f"{path}.{key}[{i}]",kind,domain,source,required=True) for i,v in enumerate(values)]

    def _a_rows(self,parent,key,path,source,columns=None,minimum=0,domain="",kind="expr"):
        rows=self._a_arr(parent,key,path,source,True)
        if rows is None:return None
        if len(rows)<minimum:self._a_error("LENGTH",path+"."+key,"Too few rows.",source)
        out=[]
        for i,row in enumerate(rows):
            q=f"{path}.{key}[{i}]"
            if not isinstance(row,list):
                self._a_error("TYPE",q,"An array row is required.",source);continue
            if columns is not None and len(row)!=columns:self._a_error("ROW_SIZE",q,"Unexpected row width.",source)
            out.append([self._numeric(v,f"{q}[{j}]",kind,domain,source,required=True) for j,v in enumerate(row)])
        return out

    def _a_pair(self,obj,xkey,ykey,path,source,minimum=2,ordered=False):
        x=self._a_vec(obj,xkey,path,source,required=True,minimum=minimum)
        y=self._a_vec(obj,ykey,path,source,required=True,minimum=minimum)
        if x is not None and y is not None and len(x)!=len(y):self._a_error("LENGTH",path,"Arrays must have matching lengths.",source)
        if ordered and x is not None:
            for i in range(1,len(x)):
                if x[i] is not None and x[i-1] is not None and x[i]<=x[i-1]:
                    self._a_error("ORDER",f"{path}.{xkey}[{i}]","Abscissas must be strictly increasing.",source)
        return x,y

    def _a_flags(self):
        motions=self.data.get("19_Motion",[])
        types={x.get("type") for x in motions if isinstance(x,dict) and isinstance(x.get("type"),str)} if isinstance(motions,list) else set()
        return bool(types & {"COIL_MOTION","MESH_MOTION_for_COIL"}),"SLIDE_MOTION" in types,"DEFORM_MOTION" in types

    def _audit_file_options(self):
        source="io/EMSInputJson.cpp"
        analysis=self.data.get("2_Analysis_Type",{})
        if isinstance(analysis,dict) and self._a_id(analysis.get("AC",0)):
            q="8_2_Calculation_Frequency"
            obj=self.data.get(q)
            if isinstance(obj,dict):
                self._a_num(obj,"NO_CALCULATION_POINTS",q,source,">=0",kind="int")
                lo=self._a_num(obj,"INITIAL_PHASE",q,source,kind="number",default=0)
                hi=self._a_num(obj,"LAST_PHSE",q,source,kind="number",default=0)
                self._a_num(obj,"PHASE_INTERVAL",q,source,">0",kind="number",required=True)
                if lo is not None and hi is not None and lo>hi:self._a_error("PHASE_ORDER",q,"The phase range must be ordered.",source)
        steps=self.data.get("8_Calculation_Step",{})
        tp=steps.get("TP_EEC") if isinstance(steps,dict) else None
        if isinstance(tp,dict):
            option=self._a_id(tp.get("TP_EEC_OPTION",0))
            if option is not None and (option < -1 or option>=3):
                q="8_Calculation_Step.TP_EEC"
                correction=self._a_num(tp,"SOURCE_CORRECTION",q,source,">=-1",kind="int",default=0)
                if correction==0 and not self._a_flags()[1]:self._a_error("TP_SLIDE",q+".SOURCE_CORRECTION","Potential correction requires slide motion.",source)
                self._a_num(tp,"NO_POLES_IN_MESH",q,source,">=0",kind="int")
                self._a_num(tp,"FUNDAMENTAL_FREQUENCY",q,source,">0" if option>=3 else ">=0",required=option>=3)
                rows=self._a_rows(tp,"MAT_IDS_IN_PHASE",q,source,minimum=1,domain="!=0",kind="expr_int")
                if rows is not None:
                    if len(rows)!=abs(option) or any(not row for row in rows) or len({len(row) for row in rows})>1:self._a_error("TP_PHASES",q+".MAT_IDS_IN_PHASE","One equally sized nonempty row per phase is required.",source)
                self.issue("incomplete","TP_ASSIGNMENT",q,"Material assignment and stateful TP-EEC updates remain unchecked.",source)
        obj=self.data.get("10_2_Output_Files")
        if not isinstance(obj,dict) or "POST_FFT" not in obj:return
        q="10_2_Output_Files.POST_FFT"
        fft=self.obj(obj["POST_FFT"],q,source=source)
        if fft is None:return
        typ=self._a_num(fft,"FFT_TYPE",q,source,"-1..1",kind="int",default=0)
        if not typ:return
        output=self.data.get("9_Output_Step",{})
        rows=output.get("OUTPUT_STEP_SET",[]) if isinstance(output,dict) else []
        if not rows or not isinstance(rows[0],list) or len(rows[0])<3:self._a_error("FFT_INTERVAL",q,"An output step interval above two is required.",source)
        else:
            interval=self._numeric(rows[0][2],"9_Output_Step.OUTPUT_STEP_SET[0][2]","expr_int","",source,required=True)
            if interval is not None and interval<=2:self._a_error("FFT_INTERVAL",q,"An output step interval above two is required.",source)
        self._a_num(fft,"FREQUENCY",q,source,">0",kind="number",required=True)
        average=self._a_id(obj.get("AVERAGE",0))
        if average==0:
            lo=self._a_num(fft,"INITIAL_PHASE",q,source,kind="number",required=True)
            hi=self._a_num(fft,"LAST_PHSE",q,source,kind="number",required=True)
            self._a_num(fft,"PHASE_INTERVAL",q,source,">0",kind="number",required=True)
            if lo is not None and hi is not None and lo>hi:self._a_error("PHASE_ORDER",q,"The phase range must be ordered.",source)
        self._a_vec(fft,"ORDERS",q,source,"!=0")
        self.issue("incomplete","FFT_DATA",q,"Sample availability and FFT computation remain unchecked.",source)

    def _audit_mesh_options(self):
        files=self.data.get("10_1_Input_Files",{})
        p="15_Block_Mesh_Generation"
        if isinstance(files,dict) and self._a_id(files.get("MESHLESS",0))!=1 and files.get("INPUT_MESH_FILE",0) in (0,0.0,"none","NONE","0"):
            part=self.data.get(p)
            if p in self.data:
                part=self.obj(part,p,source="mesh/block_mesh/generate_block_mesh.c")
                if part is not None:
                    source="mesh/block_mesh/generate_block_mesh.c"
                    for key,domain in (("ELEMENT_TYPE","0..3"),("DIVISION_TYPE","0..2"),("RATIO_TYPE","0,1"),("HYBRID","0,1")):self._a_num(part,key,p,source,domain,kind="int")
                    ratio=self._a_id(part.get("RATIO_TYPE",0))
                    for axis in "XYZ":
                        bounds=[self._a_num(part,axis+"_"+key,p,source,kind="number",required=True) for key in ("AIR_LOWER","MAT_LOWER","MAT_UPPER","AIR_UPPER")]
                        if all(v is not None for v in bounds) and bounds!=sorted(bounds):self._a_error("BLOCK_BOUNDS",p+"."+axis,"Block mesh bounds must be ordered.",source)
                        for suffix in ("AIR_LOWER","MAT","AIR_UPPER"):
                            key=axis+"DIV_"+suffix
                            count=self._a_num(part,key,p,source,kind="int",required=True)
                            if count is not None and count<0:
                                name=key+"_DIVISION"
                                if ratio==0:self._a_vec(part,name,p,source,">0",required=True,size=-count)
                                elif ratio==1:self._a_num(part,name if name in part else "DIVISION_POW_RATIO",p,source,">0",kind="number",required=True)
                    self.issue("incomplete","BLOCK_MESH_GEOMETRY",p,"Mesh creation, degeneracy and material placement remain unchecked.",source)
        p="14_2_Regular_Mesh_Condition_for_STEADY_CURRENT"
        if p not in self.data:return
        analysis=self.data.get("2_Analysis_Type",{})
        initial=self.data.get("7_Initial_Conditions",{})
        active=(isinstance(analysis,dict) and self._a_id(analysis.get("STEADY_CURRENT",0))) or (isinstance(initial,dict) and self._a_id(initial.get("DATA_TYPE",0))==2 and self._a_id(initial.get("MULTI",0)))
        if not active:return
        source="analysis/regular_mesh.c"
        rows=self.arr(self.data[p],p,source=source)
        if rows is None:return
        periods=self.data.get("14_Periodic_Boundary_Conditions",{})
        conditions=periods.get("PERIODIC_CONDITION",[]) if isinstance(periods,dict) else []
        first=conditions[0] if isinstance(conditions,list) and conditions and isinstance(conditions[0],dict) else {}
        for i,row in enumerate(rows):
            q=f"{p}[{i}]";obj=self.obj(row,q,source=source)
            if obj is None:continue
            if self._a_id(first.get("CYCLIC")) not in (1,2):self._a_error("REGULAR_PERIODIC",q,"A translational or rotational period is required.",source)
            self._a_num(obj,"VELOCITY",q,source,kind="number",required=True)
            self._a_num(obj,"REGULAR_NDIV",q,source,">0",kind="int",required=True)
            self._a_vec(obj,"REGULAR_MAT_IDS",q,source,">0",kind="expr_int",required=True,minimum=1)
        if rows:self.issue("incomplete","REGULAR_MESH_GEOMETRY",p,"Periodic mesh alignment remains unchecked.",source)

    def _audit_coordinates(self):
        source="basic/coordinate.c"
        obj=self.data.get("12_Geometry")
        if not isinstance(obj,dict):return
        geometry=self._a_id(obj.get("GEOMETRY",0))
        if geometry in (1,2,3):self._a_num(obj,"DELTA_Z_THETA","12_Geometry","io/EMSInputJson.cpp",">0",required=True)
        rows=self._a_arr(obj,"COORDINATE","12_Geometry",source)
        if rows is None:return
        for i,raw in enumerate(rows):
            q=f"12_Geometry.COORDINATE[{i}]"
            row=self.obj(raw,q,source=source)
            if row is None:continue
            self._a_num(row,"COORD_ID",q,source,">0",kind="int",required=True)
            self._a_num(row,"TYPE",q,source,"1,2",kind="int",required=True)
            for key in ("XYZ0","EX_XYZ","EZ_XYZ"):self._a_vec(row,key,q,source,required=True,size=3)
        if rows:self.issue("incomplete","COORDINATE_GEOMETRY","12_Geometry.COORDINATE","Coordinate orthogonality and all geometric uses remain unchecked.",source)

    def _a_nonzero_vector(self, values, path, source):
        if values is not None and len(values)==3 and all(v is not None for v in values) and not any(values):
            self._a_error("ZERO_VECTOR",path,"The vector must be nonzero.",source)

    def _audit_coil_elements(self,rows,path):
        source="source/coil/external_field_source.c"
        known={"UNIF","CONSTA","DIPO","MESH","MESH-","LINE","LOOP","LOOP-","GCE","GCE-","FGCE","ARC","ARC-","FARC","BRICK","BRICK-","EXMAG"}
        coordinate_types={"MESH","MESH-","LOOP","LOOP-","GCE","GCE-","FGCE","ARC","ARC-","FARC","BRICK","BRICK-","EXMAG"}
        for i,raw in enumerate(rows):
            q=f"{path}.data[{i}]"
            row=self.obj(raw,q,source=source)
            if row is None:continue
            typ=row.get("type")
            if not isinstance(typ,str) or typ not in known:
                self._a_error("COIL_TYPE",q+".type","A recognized coil element type is required.",source);continue
            if typ in coordinate_types:self._a_num(row,"COORD_ID",q,source,">=0",kind="int")
            if typ not in ("UNIF","CONSTA","DIPO","EXMAG"):self._a_num(row,"CURRENT",q,source)
            if typ in ("UNIF","CONSTA"):
                self._a_vec(row,"B_XYZ" if typ=="UNIF" else "A_XYZ",q,source,required=True,size=3)
                if typ=="UNIF":self._a_num(row,"A_FORM",q,source,"0..2",kind="int")
            elif typ=="DIPO":
                key="DBZDX" if "DBZDX" in row else "A_FORM"
                self._a_num(row,key,q,source,kind="number",required=True)
            elif typ in ("MESH","MESH-"):
                self._a_num(row,"MESH_ID",q,source,">0",kind="int",required=True)
            elif typ=="LINE":
                self._a_vec(row,"XYZ0",q,source,required=True,size=3)
                direction=self._a_vec(row,"D_XYZ",q,source,required=True,size=3)
                self._a_nonzero_vector(direction,q+".D_XYZ",source)
            elif typ in ("LOOP","LOOP-"):
                self._a_num(row,"RADIUS",q,source,">0",required=True)
                self._a_num(row,"CENTER_Z",q,source)
                for key in ("RADIAL_W","AXIAL_W"):self._a_num(row,key,q,source,">=0")
            elif typ in ("GCE","GCE-","FGCE"):
                start=self._a_vec(row,"S_XYZ",q,source,required=True,size=3)
                end=self._a_vec(row,"E_XYZ",q,source,required=True,size=3)
                if start is not None and end is not None and len(start)==len(end)==3 and all(v is not None for v in start+end) and start==end:
                    self._a_error("COIL_ENDPOINTS",q,"Start and end points must differ.",source)
                if typ!="FGCE":
                    for key in ("W1_XYZ","W2_XYZ"):
                        values=self._a_vec(row,key,q,source,required=True,size=3)
                        self._a_nonzero_vector(values,q+"."+key,source)
            elif typ in ("ARC","ARC-","FARC"):
                self._a_vec(row,"XYZ",q,source,required=True,size=3)
                self._a_num(row,"RADIUS",q,source,">0",required=True)
                if typ!="FARC":
                    for key in ("RADIAL_W","AXIAL_W"):self._a_num(row,key,q,source,">0",required=True)
                for key in ("ALPHA","BETA"):self._a_num(row,key,q,source)
                lo=self._a_num(row,"PHI1",q,source,default=0)
                hi=self._a_num(row,"PHI2",q,source,default=0)
                if lo is not None and hi is not None and lo>=hi:self._a_error("ARC_ANGLES",q,"PHI1 must be less than PHI2.",source)
            elif typ in ("BRICK","BRICK-"):
                for prefix in ("S","E"):
                    for n in range(1,5):self._a_vec(row,f"{prefix}{n}_XYZ",q,source,required=True,size=3)
            elif typ=="EXMAG":
                read=self._a_num(row,"READ_OPTION",q,source,"0,1",kind="int",required=True)
                if read==1:
                    self._a_num(row,"MAT_ID",q,source,">0",kind="int",required=True)
                    self._a_vec(row,"MXYZ",q,source,required=True,size=3)
                self.issue("incomplete","COIL_EXTERNAL_FIELD",q,"External-field data and read mode require separate checking.",source)
            if typ.endswith("-"):
                part=self._a_obj(row,"INTEG",q,source,True)
                if part is not None:
                    self._a_num(part,"NDIV",q+".INTEG",source,">=0",kind="int")
                    self._a_vec(part,"INT_XYZ",q+".INTEG",source,">=0",kind="expr_int",required=True,size=3)
            self.issue("incomplete","COIL_ELEMENT_GEOMETRY",q,"Mesh correspondence and field integration remain unchecked.",source)

    def _audit_root(self):
        source="io/EMSInputJson.cpp"
        self._audit_file_options()
        self._audit_coordinates()
        self._audit_mesh_options()
        release=self.data.get("0_Release_Number",{})
        value=release.get("RLS_NO") if isinstance(release,dict) else None
        if isinstance(value,str) and ("\0" in value or len(value.encode("utf-8",errors="surrogatepass"))>=10):
            self._a_error("RELEASE_LENGTH","0_Release_Number.RLS_NO","Release text must fit nine UTF-8 bytes and contain no null byte.",source)
        coil,slide,deform=self._a_flags()
        if coil and slide:self._a_error("MOTION_CONFLICT","19_Motion","Coil and slide motion cannot be combined.",source)
        steps=self.data.get("8_Calculation_Step")
        if isinstance(steps,dict):
            numbers=self._a_vec(steps,"NO_STEPS","8_Calculation_Step",source,">0")
            if numbers:
                for i,n in enumerate(numbers):
                    if n is not None and (not float(n).is_integer() or n>2**31-1):
                        self._a_error("STEP_INTEGER",f"8_Calculation_Step.NO_STEPS[{i}]","Step counts must be positive int32 values.",source)
            cycle=self._a_num(steps,"CYCLE","8_Calculation_Step",source,">=0",kind="expr_int",default=0)
            if cycle and numbers is not None and len(numbers)!=1:self._a_error("CYCLE_SEGMENTS","8_Calculation_Step.CYCLE","A nonzero CYCLE requires one step segment.",source)
        files=self.data.get("10_1_Input_Files")
        if isinstance(files,dict):
            if "POST_DATA_FILE" in files:self._a_error("FILE_SECTION","10_1_Input_Files.POST_DATA_FILE","Use 10_2_Output_Files.POST_DATA_FILE.",source)
            n=self._a_id(files.get("NO_MESH",0))
            if n is not None and not (n==0 or (n>=2 if slide else n==1)):
                self._a_error("MESH_COUNT","10_1_Input_Files.NO_MESH","Invalid mesh count for the selected motion.",source)

    def _audit_periodic(self):
        source="boundary/boundary_cond.c"
        p="14_Periodic_Boundary_Conditions"
        section=self.data.get(p)
        if section is None and p not in self.data:return
        section=self.obj(section,p,source=source)
        if section is None:return
        rows=self._a_arr(section,"PERIODIC_CONDITION",p,source)
        if rows is None:return
        if not rows:self._a_error("EMPTY",p+".PERIODIC_CONDITION","Omit the section when no periodic condition is used.",source)
        slide=self._a_flags()[1] or any(isinstance(x,dict) and "SLIDE_CONDITION" in x for x in rows)
        active=False
        for i,raw in enumerate(rows):
            q=f"{p}.PERIODIC_CONDITION[{i}]"
            obj=self.obj(raw,q,source=source)
            if obj is None:continue
            if self._a_id(obj.get("CYCLIC"))==0:
                self.issue("warning","INACTIVE_PERIODIC",q+".CYCLIC","Legacy checker tolerance: remove CYCLIC=0 before passing this JSON to the product.",source)
                continue
            active=True
            cyc=self._a_num(obj,"CYCLIC",q,source,"1..4",kind="int",required=True)
            self._a_num(obj,"SYMMETRY",q,source,"0,1",kind="int")
            if slide and cyc is not None and cyc>3:self._a_error("SLIDE_CYCLIC",q+".CYCLIC","Slide motion requires CYCLIC from 1 through 3.",source)
            mesh=self._a_num(obj,"MESH_NO",q,source,"0..2",kind="int",default=0)
            if mesh and (i==0 or slide):self._a_error("PERIODIC_MESH",q+".MESH_NO","Nonzero MESH_NO is supported only for additional periods without slide.",source)
            analysis=self.data.get("2_Analysis_Type",{})
            geometry=self.data.get("12_Geometry",{})
            active_geometry=not (isinstance(analysis,dict) and self._a_id(analysis.get("STATIC",0))==4) and not (isinstance(geometry,dict) and self._a_id(geometry.get("ADD_SYMMETRY",0))==-1)
            if active_geometry:
                if cyc in (1,4):
                    xyz=self._a_vec(obj,"DXYZ",q,source,required=True,size=3)
                    if xyz is not None and len(xyz)==3 and all(v is not None for v in xyz):
                        ok=(sum(v>0 for v in xyz)==1 and sum(v==0 for v in xyz)==2) if cyc==1 else xyz[0]==0 and xyz[1]==0 and xyz[2]!=0
                        if not ok:self._a_error("PERIODIC_DIRECTION",q+".DXYZ","Invalid periodic direction.",source)
                    if cyc==4:
                        self._a_num(obj,"PITCH",q,source,"!=0",kind="number",required=True)
                        self._a_num(obj,"DEFORM",q,source,"0,1",kind="int")
                elif cyc in (2,3):
                    angle=self._a_num(obj,"ANGLE",q,source,"(0,360]",required=True)
                    if angle==180:self._a_num(obj,"SEPERATE_ANGLE",q,source,required=True)
            slides=self._a_arr(obj,"SLIDE_CONDITION",q,source)
            if slides is None:continue
            if not slides:self._a_error("EMPTY",q+".SLIDE_CONDITION","At least one slide entry is required.",source)
            for j,entry in enumerate(slides):
                z=f"{q}.SLIDE_CONDITION[{j}]"
                part=self.obj(entry,z,source=source)
                if part is None:continue
                # The first row establishes the slide mode; additional rows
                # are checked only for the fields handled by their branch.
                if j==0:
                    count=sum(k in part for k in ("SLIDE_NDIV","MOVING_DIRECTION_MAT_ID"))
                    if count!=1:self._a_error("SLIDE_MODE",z,"Specify exactly one slide direction mode.",source)
                    for key in ("SLIDE_NDIV","MOVING_DIRECTION_MAT_ID"):self._a_num(part,key,z,source,">0",kind="int")
                    self._a_num(part,"SLIDE_MAT_ID",z,source,">0,-1",kind="int")
                    self._a_num(part,"FITNESS",z,source,"[0,0.5)",kind="number")
                if "LINE_INPUT" in part:
                    self._audit_slide_lines(part["LINE_INPUT"],z+".LINE_INPUT",source)
        if active:self.issue("incomplete","PERIODIC_DETAIL",p,"Periodic geometry and mesh correspondence remain unchecked.",source)

    def _audit_slide_lines(self,raw,path,source):
        part=self.obj(raw,path,source=source)
        if part is None:return
        self._a_num(part,"MESH_NO",path,source,">=0",kind="int")
        lines=self._a_rows(part,"START_END_XYZ",path,source,columns=6,minimum=1)
        divisions=self._a_vec(part,"DIVISION",path,source,">=1")
        if divisions is not None:
            if lines is not None and len(divisions)!=len(lines):self._a_error("LENGTH",path+".DIVISION","One division count per line is required.",source)
            for i,n in enumerate(divisions):
                if n is not None and (not float(n).is_integer() or n>2**31-1):self._a_error("DIVISION_INTEGER",f"{path}.DIVISION[{i}]","Division counts must be positive int32 values.",source)

    def _audit_time_functions(self):
        source="time_function/time_evolutions.c"
        rows=self.arr(self.data.get("18_Time_Function"),"18_Time_Function",source=source) if "18_Time_Function" in self.data else None
        if rows is None:
            if "18_Time_Function" not in self.data:self._a_error("REQUIRED","18_Time_Function","An array is required.",source)
            return set()
        ids=set()
        self._a_pending_time=[]
        for i,raw in enumerate(rows):
            p=f"18_Time_Function[{i}]"
            obj=self.obj(raw,p,source=source)
            if obj is None:continue
            ident=self._a_num(obj,"TIME_ID",p,source,">0",kind="int",required=True)
            op=self._a_num(obj,"OPTION",p,source,"0,1,2,3,4,11",kind="int",required=True)
            if ident is not None:
                if ident in ids:self._a_error("DUPLICATE_ID",p+".TIME_ID","Duplicate TIME_ID.",source)
                ids.add(ident)
            if op==0:
                for key in ("C0","C1","C2","C3","C4","C5","C6","TEXP","TCYCLE","PHASE4"):
                    self._a_num(obj,key,p,source,">=0" if key in ("TEXP","TCYCLE") else "",required=key in ("C0","TEXP"))
            elif op==1:
                self._a_pair(obj,"TIME","VALUE",p,source)
                self._a_num(obj,"CYCLE",p,source,">=0")
            elif op==2:
                self._a_num(obj,"AMPLITUDE",p,source,required=True)
                analysis=self.data.get("2_Analysis_Type",{})
                ac=self._a_id(analysis.get("AC",0)) if isinstance(analysis,dict) else 0
                release=self.data.get("0_Release_Number",{})
                value=release.get("RLS_NO","") if isinstance(release,dict) else ""
                try:version=float(value.lstrip("rR"))
                except (ValueError,TypeError):version=None
                required=not ac or (version is not None and version<7.9)
                self._a_num(obj,"TCYCLE",p,source,">0",required=required)
                self._a_num(obj,"PHASE",p,source)
            elif op==3:
                dynamic=self._a_obj(obj,"DYNAMIC",p,source,True)
                if dynamic is not None:self._audit_dynamic(dynamic,p+".DYNAMIC",ids)
            elif op==4:
                part=self._a_obj(obj,"PSIM",p,source,True)
                if part is not None:
                    self._a_num(part,"PSIM_IN",p+".PSIM",source,">0",kind="int",required=True)
                    self._a_num(part,"PSIM_OUT",p+".PSIM",source,">=0",kind="int",required=True)
            elif op==11:
                if not isinstance(obj.get("MATH_EQ"),str) or not obj.get("MATH_EQ"):
                    self._a_error("MATH_EQUATION",p+".MATH_EQ","A nonempty equation string is required.",source)
                else:self.issue("incomplete","MATH_EQUATION",p+".MATH_EQ","Equation syntax and time evaluation require the product parser.",source)
            if op is not None:self.issue("incomplete","TIME_DETAIL","18_Time_Function","Function values, coupling and runtime update state remain unverified.",source)
        for ref,path,src in self._a_pending_time:
            if ref not in ids:self._a_error("TIME_REFERENCE",path,"Undefined time function.",src)
        return ids

    def _a_electric(self):
        a=self.data.get("2_Analysis_Type",{})
        return isinstance(a,dict) and self._a_id(a.get("STATIC",0)) in (2,3)

    def _a_material_ids(self):
        root=self.data.get("16_Material_Properties",{})
        rows=root.get("16_1_3D_Element_Properties",[]) if isinstance(root,dict) else []
        return {self._a_id(v.get("MAT_ID")) for v in rows if isinstance(v,dict) and self._a_id(v.get("MAT_ID")) is not None} if isinstance(rows,list) else set()

    def _audit_anisotropy(self,parent,key,path):
        source="property/mat_property.c:read_anisotropy"
        part=self._a_obj(parent,key,path,source)
        if part is None:return
        q=path+"."+key
        self._a_num(part,"COORD_ID",q,source,">=0",kind="int",required=True)
        self._a_vec(part,"FACTOR_XYZ",q,source,">=0",required=True,size=3)

    def _audit_complex(self,parent,key,path,prefix):
        source="property/mat_property.c:read_complex_value"
        part=self._a_obj(parent,key,path,source)
        if part is None:return
        q=path+"."+key
        if prefix+"_Re" in part:
            for k in ("_Re","_Im"):self._a_num(part,prefix+k,q,source,kind="number",required=True)
        elif prefix+"_Re_XYZ" in part:
            self._a_num(part,"COORD_ID",q,source,">=0",kind="int",required=True)
            for k in ("_Re_XYZ","_Im_XYZ"):self._a_vec(part,prefix+k,q,source,required=True,size=3)
        else:self._a_error("COMPLEX_DATA",q,"Real/imaginary scalar or XYZ components are required.",source)

    def _audit_materials(self):
        source="property/mat_property.c"
        root=self.data.get("16_Material_Properties")
        if not isinstance(root,dict):return
        analysis=self.data.get("2_Analysis_Type",{})
        nonlinear=self._a_id(analysis.get("NON_LINEAR",0)) if isinstance(analysis,dict) else 0
        rows=root.get("16_1_3D_Element_Properties",[])
        if isinstance(rows,list):
            for i,mat in enumerate(rows):
                if not isinstance(mat,dict):continue
                p=f"16_Material_Properties.16_1_3D_Element_Properties[{i}]"
                if self._a_flags()[2]:
                    for key in ("is_RIGID","is_DEFORM"):
                        self._a_num(mat,key,p,source,">=0",kind="int")
                mag=self._a_obj(mat,"MagneticProperty",p,source)
                if mag is not None and not self._a_electric():
                    q=p+".MagneticProperty"
                    self._a_num(mag,"TEMP_DEPEND_BH_CURVE_ID",q,source,">=0",kind="int")
                    if "MU_XYZ" in mag:self._audit_anisotropy(mag,"MU_XYZ",q)
                    if "MU_COMPLEX" in mag and isinstance(analysis,dict) and self._a_id(analysis.get("AC",0)):self._audit_complex(mag,"MU_COMPLEX",q,"MU")
                    if nonlinear in (1,2,3):
                        if "BH_CURVE_XYZ" in mag:
                            part=self._a_obj(mag,"BH_CURVE_XYZ",q,source)
                            if part is not None:
                                z=q+".BH_CURVE_XYZ"
                                self._a_num(part,"COORD_ID",z,source,">=0",kind="int",required=True)
                                self._a_vec(part,"BH_XYZ_ID",z,source,">=0",kind="expr_int",required=True,size=3)
                                self._a_vec(part,"MU_XYZ",z,source,">=0",required=True,size=3)
                        elif "TEMP_DEPEND_BH_CURVE_ID" not in mag and "ANISOTROPY2D" in mag:
                            part=self._a_obj(mag,"ANISOTROPY2D",q,source)
                            if part is not None:
                                z=q+".ANISOTROPY2D"
                                self._a_num(part,"COORD_ID",z,source,">=0",kind="int",required=True)
                                self._a_num(part,"BH_XY",z,source,">0",kind="int",required=True)
                                self._a_num(part,"BH_Z",z,source,kind="expr_int")
                                self._a_num(part,"MU_Z",z,source,">=0")
                        elif nonlinear==1 and not any(k in mag for k in ("TEMP_DEPEND_BH_CURVE_ID","ANISOTROPY2D")) and "HYSTERESIS" in mag:
                            h=self._a_obj(mag,"HYSTERESIS",q,source)
                            if h is not None:
                                z=q+".HYSTERESIS"
                                self._a_num(h,"COORD_ID",z,source,">=0",kind="int",required=True)
                                self._a_num(h,"MU_Z",z,source,">=1",kind="number",required=True)
                                self._a_num(h,"DB_CAL",z,source,">0",kind="number",required=True)
                                if "J_A_Model" in h:
                                    model=self._a_obj(h,"J_A_Model",z,source)
                                    if model is not None:
                                        for k in ("MS","K","C","A","ALPHA"):self._a_vec(model,k,z+".J_A_Model",source,required=True,size=2)
                                elif "Play_Model" in h:
                                    model=self._a_obj(h,"Play_Model",z,source)
                                    if model is not None:
                                        u=z+".Play_Model"
                                        self._a_num(model,"PLAY_ID",u,source,">0",kind="int",required=True)
                                        self._a_num(model,"DB_FACTOR",u,source,kind="number",required=True)
                                        self._a_num(model,"B_MIN_LOSS_CORRECTION",u,source,kind="number",required=True)
                electric=self._a_obj(mat,"ElectricProperty",p,source)
                if electric is not None:
                    q=p+".ElectricProperty"
                    for branch,basekey,xyz in (("conductivity","SIGMA","SIGMA_XYZ"),("permittivity","EPS","EPS_XYZ")):
                        part=self._a_obj(electric,branch,q,source)
                        if part is None:continue
                        z=q+"."+branch
                        if xyz in part:
                            if basekey not in part:self._a_error("ANISOTROPY_BASE",z+"."+basekey,"Anisotropy requires its scalar base.",source)
                            elif self._a_electric():self._a_num(part,basekey,z,source,">0")
                            self._audit_anisotropy(part,xyz,z)
                        if branch=="conductivity":
                            temp=self._a_num(part,"TEMP_DEPEND_SIGMA_ID",z,source,">=0",kind="int",default=0)
                            if temp and xyz in part and not self._a_electric():
                                self._a_error("CONDUCTIVITY_MODE",z,"Temperature-dependent conductivity must be isotropic.",source)
                        elif "EPS" not in part and "EPS_COMPLEX" in part and isinstance(analysis,dict) and self._a_id(analysis.get("AC",0)):
                            self._audit_complex(part,"EPS_COMPLEX",z,"EPS")
        surfaces=root.get("16_2_2D_Element_Properties",[])
        if not isinstance(surfaces,list):return
        for i,mat in enumerate(surfaces):
            if not isinstance(mat,dict):continue
            p=f"16_Material_Properties.16_2_2D_Element_Properties[{i}]"
            kinds=[k for k in ("SURFACE_IMPEDANCE","GAP_ELEMENT","THIN_CONDUCTOR","SHELL_COIL","SURFACE_RC_INTERFACE") if k in mat]
            if len(kinds)!=1:self._a_error("SURFACE_PROPERTY",p,"Exactly one surface property type is required.",source)
            for key in kinds:
                part=self._a_obj(mat,key,p,source)
                if part is None:continue
                q=p+"."+key
                if key=="SURFACE_IMPEDANCE":
                    self._a_num(part,"SIGMA",q,source,">0",required=True)
                    self._a_num(part,"MU",q,source,">=1",required=True)
                    self._a_num(part,"IMP_TYPE",q,source,"0..4",kind="int")
                elif key=="GAP_ELEMENT":
                    self._a_num(part,"THICKNESS",q,source,">=0")
                    self._a_num(part,"MU",q,source,">=1")
                elif key=="THIN_CONDUCTOR":
                    self._a_num(part,"THICKNESS",q,source,">0",required=True)
                    value=self._a_num(part,"SIGMA",q,source,required=True)
                    if value==0:self._a_error("ZERO_CONDUCTIVITY",q+".SIGMA","Conductivity must be nonzero.",source)
                    if (value is not None and value<0) or "SIGMA_XYZ" in part:
                        if "SIGMA_XYZ" not in part:self._a_error("REQUIRED",q+".SIGMA_XYZ","Negative conductivity selects anisotropy and requires its data.",source)
                        self._audit_anisotropy(part,"SIGMA_XYZ",q)
                    self._a_num(part,"TEMP_DEPEND_SIGMA_ID",q,source,">=0",kind="int")
                    if "TEMP_DEPEND_SIGMA_ID" in part:self.issue("incomplete","THIN_TEMPERATURE",q,"Thin-conductor temperature behavior is not verified.",source)
                elif key=="SHELL_COIL":
                    self._a_num(part,"THICKNESS",q,source,">0",required=True)
                    self._a_num(part,"SIGMA",q,source,">=0")
                else:
                    self.issue("incomplete","SURFACE_RC_DETAIL",q,"Surface RC details remain unverified.",source)

    def _audit_dynamic(self,obj,path,time_ids):
        source="option/dynamic_motion/dynamic_motion.c"
        pos=self._a_num(obj,"INITIAL_POSITION",path,source,required=True)
        low=self._a_num(obj,"LOWER_LIMIT",path,source,required=True)
        high=self._a_num(obj,"UPPER_LIMIT",path,source,default=0)
        for key in ("INITIAL_VELOCITY","CONST_FORCE","MASS_ACCELERATION"):self._a_num(obj,key,path,source)
        for key in ("POSITION_ERROR","STATIC_FRICTION","CONST_DISPLACEMENT"):self._a_num(obj,key,path,source,">=0")
        for key in ("LOWER_REFLECTION","UPPER_REFLECTION"):self._a_num(obj,key,path,source,"[0,1]")
        if pos is not None and low is not None and low!=-999 and pos<low:self._a_error("INITIAL_LIMIT",path+".LOWER_LIMIT","Initial position is below its limit.",source)
        if pos is not None and high is not None and high!=999 and pos>high:self._a_error("INITIAL_LIMIT",path+".UPPER_LIMIT","Initial position is above its limit.",source)
        if "MASS" not in obj and "POSITION_DEPEND_MASS" not in obj:self._a_error("DYNAMIC_MASS",path,"MASS or POSITION_DEPEND_MASS is required.",source)
        self._a_num(obj,"MASS",path,source,">0")
        force=self._a_num(obj,"TIME_CONST_FORCE",path,source,">=0",kind="int")
        if force:self._a_pending_time.append((force,path+".TIME_CONST_FORCE",source))
        table=self._a_obj(obj,"POSITION_DEPEND_MASS",path,source)
        if table is not None:
            q=path+".POSITION_DEPEND_MASS"
            self._a_pair(table,"POSITION","MASS",q,source)
            self._a_num(table,"OPTION",q,source,kind="int")
            self.issue("incomplete","MASS_TABLE_POLICY",q,"Discontinuities, equal positions and OPTION policy remain on hold.",source)
        coupling=self._a_obj(obj,"PSIM_COUPLING",path,source)
        if coupling is not None:
            for key in ("PSIM_IN","PSIM_FORCE_OUT","PSIM_POS_OUT","PSIM_V_OUT","PSIM_CONST_F_IN"):self._a_num(coupling,key,path+".PSIM_COUPLING",source,">=0",kind="int")
        for key,spring in (("SPRING",True),("DAMPER",False)):
            rows=self._a_arr(obj,key,path,source)
            if rows is None:continue
            for i,raw in enumerate(rows):
                q=f"{path}.{key}[{i}]"
                model=self.obj(raw,q,source=source)
                if model is None:continue
                low=self._a_num(model,"LOWER_RANGE",q,source,default=0)
                high=self._a_num(model,"UPPER_RANGE",q,source,default=0)
                if low is not None and high is not None and low>high:self._a_error("RANGE_ORDER",q,"LOWER_RANGE must not exceed UPPER_RANGE.",source)
                choices=("LinearSpring","NonlinearSpring") if spring else ("AnalysisInput","PositionFunction","VelocityFunction")
                selected=[k for k in choices if k in model]
                if len(selected)!=1:self._a_error("MECHANICAL_MODEL",q,"Exactly one spring or damper model is required.",source)
                for name in selected:
                    part=self._a_obj(model,name,q,source)
                    if part is None:continue
                    z=q+"."+name
                    if name=="LinearSpring":
                        for field in ("SPRING_CONST","EQUIL_POSITION"):self._a_num(part,field,z,source)
                    elif name=="AnalysisInput":
                        for field in ("C0","C1","C2","C3"):self._a_num(part,field,z,source)
                    else:
                        x="VELOCITY" if name=="VelocityFunction" else "POSITION"
                        y="C1" if name=="PositionFunction" else "FORCE"
                        self._a_pair(part,x,y,z,source,ordered=True)
        region=self._a_obj(obj,"FORCE_INTEGRATION_REGION",path,source,True)
        if region is not None:
            q=path+".FORCE_INTEGRATION_REGION"
            region_type=self._a_num(region,"MOTION_TYPE",q,source,"0,1",kind="int",required=True)
            self._a_num(region,"REGION_FACTOR",q,source,">=0",kind="number")
            self._a_num(region,"FORCE_TYPE",q,source,"0,1",kind="int")
            values=self._a_vec(region,"MAT_IDS",q,source,">0",kind="int")
            if values is None:
                root=self.data.get("16_Material_Properties",{})
                mats=root.get("16_1_3D_Element_Properties",[]) if isinstance(root,dict) else []
                values=[self._a_id(m.get("MAT_ID")) for m in mats if isinstance(m,dict) and "add_FORCE_for_DYNAMIC_MOTION" in m] if isinstance(mats,list) else []
            if region_type==0 and not values:self._a_error("FORCE_REGION",q,"A material force integration region is required.",source)
            if values is not None:
                known=self._a_material_ids()
                for i,v in enumerate(values):
                    if v is not None and v not in known:self._a_error("MATERIAL_REFERENCE",f"{q}.MAT_IDS[{i}]","Undefined 3D material ID.",source)
        self.issue("incomplete","DYNAMIC_DETAIL",path,"Mechanical interpretation, mesh forces and live update counts require product state.",source)

    def _audit_sources(self,time_ids):
        source="source/field_sources.c"
        rows=self.data.get("17_Field_Source")
        if not isinstance(rows,list):return
        known_series={}
        for i,row in enumerate(rows):
            if isinstance(row,dict):
                for kind,body in row.items():
                    if isinstance(body,dict) and "SERIES_ID" in body:
                        ident=self._a_id(body["SERIES_ID"])
                        if ident is not None:known_series[ident]=(i,kind)
        for i,row in enumerate(rows):
            if not isinstance(row,dict):continue
            if "SUFCUR" in row and "SUFCUR2" in row:self._a_error("SURFACE_SOURCE_CONFLICT",f"17_Field_Source[{i}]","SUFCUR and SUFCUR2 must be separate entries.",source)
            active=[k for k in row if k in {"COIL","ELMCUR","SDEFCOIL","PHICOIL","DCCURR","MAGNET","SUFCUR","SUFCUR2","MPOTSUF","NETWORK","CIRCUIT","EXTERNAL_FIELD","GIVEN_POTENTIAL"}]
            if "COIL_LINE_APPROX_LIMIT" in row:self._a_num(row,"COIL_LINE_APPROX_LIMIT",f"17_Field_Source[{i}]",source,">=0",kind="number")
            if len(active)!=1:continue
            for kind,body in row.items():
                if kind not in active or not isinstance(body,dict):continue
                p=f"17_Field_Source[{i}].{kind}"
                if kind=="NETWORK":
                    self._audit_network(body,p,time_ids,known_series);continue
                if kind=="CIRCUIT":
                    self._audit_circuit(body,p,time_ids,known_series);continue
                if kind=="COIL":
                    self._a_num(body,"TIME_ID",p,source,">=0",kind="int")
                    self._a_num(body,"IN_ROTOR",p,source,"0,1",kind="int")
                    self._a_num(body,"POTENTIAL",p,source,">=0",kind="int")
                    self._a_num(body,"TO_MESHED_COIL",p,source,"0,1",kind="int")
                    if self._a_flags()[0]:self._a_num(body,"MOTION_ID",p,source,">=0",kind="int")
                    data=self._a_arr(body,"data",p,source,True)
                    if data is not None:
                        if not data:self._a_error("EMPTY",p+".data","At least one coil element is required.",source)
                        self._audit_coil_elements(data,p)
                elif kind=="MAGNET":
                    self._a_num(body,"INPUT_TYPE",p,source,"0..5",kind="int")
                    self._a_num(body,"IN_ROTOR",p,source,"0",kind="int")
                    if "data" in body:
                        data=self._a_arr(body,"data",p,source)
                        if data is not None and not data:self._a_error("EMPTY",p+".data","At least one magnet entry is required.",source)
                    else:self._a_num(body,"NO_ELEMS",p,source,">0",kind="int",required=True)
                    self._audit_magnet(body,p)
                elif kind in ("ELMCUR","SDEFCOIL","PHICOIL","DCCURR"):
                    if kind=="DCCURR":
                        ids=self._a_vec(body,"MAT_IDS",p,source,">0",kind="expr_int",required=True,minimum=1)
                        sigma=self._a_vec(body,"SIGMA",p,source,">0",required=True,minimum=1)
                        if ids is not None and sigma is not None and len(ids)!=len(sigma):self._a_error("LENGTH",p,"Material and conductivity arrays must match.",source)
                        self._a_num(body,"SMAT_ID",p,source,">0",kind="int",required=True)
                    else:
                        data=self._a_arr(body,"data",p,source,True)
                        if data is not None:
                            if not data:self._a_error("EMPTY",p+".data","A nonempty source data array is required.",source)
                            for j,raw in enumerate(data):
                                q=f"{p}.data[{j}]";part=self.obj(raw,q,source=source)
                                if part is None:continue
                                if kind=="PHICOIL":
                                    self._a_vec(part,"MAT_IDS",q,source,kind="expr_int",required=True,minimum=1)
                                else:self._a_num(part,"MAT_ID",q,source,">0",kind="int",required=True)
                                if kind=="ELMCUR":
                                    for key in ("IN_SURFACE","OUT_SURFACE"):self._a_num(part,key,q,source,"1..6",kind="int",required=True)
                                elif kind=="SDEFCOIL":self._a_vec(part,"SMAT_IDS",q,source,">0",kind="expr_int",required=True,size=4)
                                else:self._a_num(part,"SMAT_ID",q,source,">0",kind="int",required=True)
                elif kind in ("SUFCUR","SUFCUR2"):
                    a=self.data.get("2_Analysis_Type",{})
                    if isinstance(a,dict) and self._a_id(a.get("STATIC",0)) in (1,2,3,4) and not self._a_id(a.get("STEADY_CURRENT",0)):
                        self._a_error("SURFACE_SOURCE_ANALYSIS",p,"This surface source is not available for the static analysis.",source)
                    self._a_num(body,"TIME_ID",p,source,">=0",kind="int")
                    if kind=="SUFCUR":self._a_num(body,"SMAT_ID",p,source,">0",kind="int",required=True)
                    else:
                        self._a_num(body,"IN_ROTOR",p,source,"0,1",kind="int")
                        data=self._a_arr(body,"data",p,source,True)
                        if data is not None:
                            if not data:self._a_error("EMPTY",p+".data","A nonempty source data array is required.",source)
                            for j,raw in enumerate(data):
                                q=f"{p}.data[{j}]";part=self.obj(raw,q,source=source)
                                if part is not None:
                                    self._a_num(part,"SMAT_ID",q,source,">0",kind="int",required=True)
                                    self._a_vec(part,"MAT_IDS",q,source,kind="expr_int",required=True,minimum=1)
        if rows:self.issue("incomplete","SOURCE_DETAIL","17_Field_Source","Source geometry and mesh-dependent assignments remain partially unchecked.",source)

    def _audit_network(self,obj,path,time_ids,known_series):
        source="source/network/network.c"
        self._a_num(obj,"PREDICTOR_MODIFIER",path,source,"0..2",kind="int")
        rows=self._a_arr(obj,"data",path,source,True)
        if rows is None:return
        elements={};tables=set()
        valid={"R","SWITCH","VR","L","C","FEM","VPS","CPS1","CPS","D1","D2","EQ","TAB","M","TABLE"}
        for i,raw in enumerate(rows):
            p=f"{path}.data[{i}]"
            e=self.obj(raw,p,source=source)
            if e is None:continue
            kind=e.get("type")
            if not isinstance(kind,str) or kind not in valid:
                self._a_error("NETWORK_TYPE",p+".type","A supported NETWORK element type is required.",source);continue
            if kind=="TABLE":
                entries=self._a_arr(e,"data",p,source)
                tables=set()
                if entries is not None:
                    for j,entry in enumerate(entries):
                        q=f"{p}.data[{j}]"
                        t=self.obj(entry,q,source=source)
                        if t is None:continue
                        ident=self._a_num(t,"TABLE_ID",q,source,">0",kind="int",required=True)
                        self._a_pair(t,"CURRENT","VOLTAGE",q,source)
                        if ident is not None:tables.add(ident)
                continue
            ident=self._a_num(e,"ID",p,source,">0",kind="int",required=True)
            if kind=="M":
                a=self._a_num(e,"L1_ID",p,source,">0",kind="int",required=True)
                b=self._a_num(e,"L2_ID",p,source,">0",kind="int",required=True)
                if a is not None and b is not None and a==b:self._a_error("MUTUAL_REFERENCE",p,"Mutual inductance requires distinct references.",source)
                for key,ref in (("L1_ID",a),("L2_ID",b)):
                    if ref is not None and ref not in elements:self._a_error("NETWORK_REFERENCE",p+"."+key,"Define the referenced element before M.",source)
                    elif ref in elements and elements[ref]!="L":self.issue("incomplete","MUTUAL_ELEMENT_KIND",p+"."+key,"The reader accepts a non-L reference; its physical meaning is not verified.",source)
                self._a_num(e,"MUTUAL_INDUCTANCE",p,source,required=True)
                continue
            start=self._a_num(e,"START",p,source,">0",kind="int",required=True)
            end=self._a_num(e,"END",p,source,">0",kind="int",required=True)
            if start is not None and start==end:self._a_error("NETWORK_NODES",p,"START and END must differ.",source)
            if ident is not None:
                if ident in elements:self._a_error("DUPLICATE_ID",p+".ID","Duplicate NETWORK element ID.",source)
                elements[ident]=kind
            for sub,key in (("SETI","INITIAL_CURRENT"),("SETV","INITIAL_VOLTAGE")):
                if (kind=="L" and sub=="SETI") or (kind in ("R","VR","C","D1","D2","EQ","TAB") and sub=="SETV"):
                    part=self._a_obj(e,sub,p,source)
                    if part is not None:self._a_num(part,key,p+"."+sub,source)
            if kind in ("VR","VPS","CPS1","CPS","SWITCH"):
                tid=self._a_num(e,"TIME_ID",p,source,">=0",kind="int",default=0)
                if tid and tid not in time_ids:self._a_error("TIME_REFERENCE",p+".TIME_ID","Undefined time function.",source)
            fields={"R":(("RESISTANCE",">=0"),),"L":(("INDUCTANCE",""),),"C":(("CAPACITANCE",">=0"),),"D1":(("R1",">=0"),("R2",">=0")),"D2":(("V0",">0"),("I0",">0"))}
            for key,domain in fields.get(kind,()):self._a_num(e,key,p,source,domain,required=True)
            if kind=="FEM":
                ref=self._a_num(e,"SERIES_ID",p,source,">0",kind="int",required=True)
                if ref is not None and ref not in known_series:self._a_error("SOURCE_REFERENCE",p+".SERIES_ID","Undefined field source.",source)
            elif kind=="CPS1":
                self._a_num(e,"INTERNAL_RESISTANCE",p,source,">=0")
                # The original integer reader ignores an optional wrong type.
                if "WRITE_OPTION" in e and self._a_id(e["WRITE_OPTION"]) is not None:self._a_num(e,"WRITE_OPTION",p,source,"0,1",kind="int")
            elif kind=="SWITCH":
                on=self._a_num(e,"ON_RES",p,source,">=0",default=0)
                off=self._a_num(e,"OFF_RES",p,source,">=0",default=0)
                if on is not None and off is not None and off<on:self._a_error("SWITCH_RESISTANCE",p,"OFF_RES must be at least ON_RES.",source)
            elif kind=="TAB":
                tid=self._a_num(e,"TABLE_ID",p,source,">0",kind="int",required=True)
                if tid is not None and tid not in tables:self._a_error("TABLE_REFERENCE",p+".TABLE_ID","Define TABLE before TAB.",source)
            elif kind=="EQ":
                if not isinstance(e.get("MATH_EQ"),str) or not e.get("MATH_EQ"):self._a_error("MATH_EQUATION",p+".MATH_EQ","A nonempty equation string is required.",source)
                else:self.issue("incomplete","MATH_EQUATION",p+".MATH_EQ","Product equation syntax is not evaluated here.",source)

    def _audit_circuit(self,obj,path,time_ids,known_series):
        source="source/circuit.c"
        for key in ("REGION_FACTOR","REGION_PARALLEL"):self._a_num(obj,key,path,source,">=1",kind="number")
        series=self._a_vec(obj,"SERIES_IDS",path,source,kind="expr_int",required=True,minimum=1)
        n=len(series or [])
        if series:
            for i,ref in enumerate(series):
                if ref is not None and ref not in known_series:self._a_error("SOURCE_REFERENCE",f"{path}.SERIES_IDS[{i}]","Undefined circuit field source.",source)
        powers=self._a_arr(obj,"POWER_SUPPLIES",path,source) if obj.get("POWER_SUPPLIES") is not None else []
        m=len(powers or [])
        for key,modekey,maxmode in (("INDUCTANCE_MATRIX","IN_IND",2),("RESISTANCE_MATRIX","IN_RES",2),("CONNECTION_MATRIX","IN_CON",1)):
            part=self._a_obj(obj,key,path,source,True)
            if part is None:continue
            q=path+"."+key
            mode=self._a_num(part,modekey,q,source,f"0..{maxmode}",kind="int",default=0)
            if mode==2 or (key=="CONNECTION_MATRIX" and mode==1):continue
            if mode==1:
                self._a_vec(part,"MATRIX",q,source,required=True,minimum=n)
            elif mode==0:
                rows=self._a_rows(part,"MATRIX",q,source,minimum=n)
                if rows is not None:
                    for i,row in enumerate(rows[:n]):
                        minimum=m if key=="CONNECTION_MATRIX" else i+1
                        if len(row)<minimum:self._a_error("MATRIX_COLUMNS",f"{q}.MATRIX[{i}]","Too few matrix columns.",source)
        if powers is not None:
            for i,raw in enumerate(powers):
                q=f"{path}.POWER_SUPPLIES[{i}]"
                power=self.obj(raw,q,source=source)
                if power is None:continue
                self._a_num(power,"PS_ID",q,source,">0",kind="int",required=True)
                self._a_num(power,"TYPE",q,source,"0,1",kind="int",required=True)
                tid=self._a_num(power,"TIME_ID",q,source,">=0",kind="int",required=True)
                if tid and tid not in time_ids:self._a_error("TIME_REFERENCE",q+".TIME_ID","Undefined power-supply time function.",source)
                self._a_num(power,"INITIAL_CURRENT",q,source,kind="number")
        self.issue("incomplete","CIRCUIT_DETAIL",path,"Coil geometry, initial solutions and live circuit behavior remain unverified.",source)

    def _audit_motion(self,time_ids):
        source="option/dynamic_motion/motion.c"
        rows=self.data.get("19_Motion")
        if not isinstance(rows,list):return
        deformation_ids=set()
        for i,obj in enumerate(rows):
            if not isinstance(obj,dict):continue
            p=f"19_Motion[{i}]"
            typ=obj.get("type")
            if typ not in ("COIL_MOTION","MESH_MOTION_for_COIL","SLIDE_MOTION","DEFORM_MOTION"):
                self._a_error("MOTION_TYPE",p+".type","Unknown or missing motion type.",source);continue
            part=obj.get("motion_data")
            if isinstance(part,dict):
                ident=self._a_num(part,"MOTION_ID",p+".motion_data",source,">0",kind="int",required=True)
                self._a_num(part,"COORD_ID",p+".motion_data",source,">=0",kind="int")
                for key in ("X_TIME_ID","Y_TIME_ID","Z_TIME_ID","PHI_TIME_ID"):self._a_num(part,key,p+".motion_data",source,">=0",kind="int")
                if typ=="DEFORM_MOTION" and ident is not None:deformation_ids.add(ident)
            if typ=="SLIDE_MOTION":
                a=self.data.get("2_Analysis_Type",{})
                ac=self._a_id(a.get("AC",0)) if isinstance(a,dict) else 0
                if ac:self._a_num(obj,"SUBERI",p,source,required=True)
            elif typ=="DEFORM_MOTION":
                src="option/deform/deformation.c"
                self._a_num(obj,"MESH_NO",p,src,">=0",kind="int")
                self._a_num(obj,"CONTROL_ELEM_MAT_ID",p,src,">=0",kind="int")
                self._a_num(obj,"FEMAP_out",p,src,"0,1",kind="int")
                values=self._a_vec(obj,"POSITIONS",p,src,required=True,size=2)
                if values and len(values)==2 and values[0] is not None and values[0]==values[1]:self._a_error("DEFORM_POSITIONS",p+".POSITIONS","The two control positions must differ.",src)
        # Tags select an existing motion; zero explicitly selects none.
        # Keep missing/dead mesh-region resolution unverified.
        root=self.data.get("16_Material_Properties",{})
        if isinstance(root,dict) and deformation_ids:
            for name in ("16_1_3D_Element_Properties","16_2_2D_Element_Properties"):
                mats=root.get(name,[])
                if not isinstance(mats,list):continue
                for i,mat in enumerate(mats):
                    if not isinstance(mat,dict):continue
                    for key in ("is_RIGID","is_DEFORM"):
                        value=self._a_num(mat,key,f"16_Material_Properties.{name}[{i}]",source,">=0",kind="int")
                        if value and value not in deformation_ids:
                            self.issue("incomplete","DEFORM_TAG_REFERENCE",f"16_Material_Properties.{name}[{i}].{key}","No matching deformation motion was found; mesh-region applicability needs review.",source)

    def _audit_magnet(self,obj,path):
        source="source/magnet/magnetization.c"
        mode=self._a_id(obj.get("INPUT_TYPE",0))
        if mode is None:return
        analysis=self.data.get("2_Analysis_Type",{})
        nonlinear=self._a_id(analysis.get("NON_LINEAR",0)) if isinstance(analysis,dict) else 0
        if mode in (4,5) and nonlinear!=1:self._a_error("MAGNET_ANALYSIS",path,"Nonlinear magnets require NON_LINEAR=1.",source)
        if mode==5 and not any(k in self.data for k in ("20_2_TempDepend_BH_Curve","20_5_TempDepend_Magnet_BH_Curve","21_TempDepend_Sigma_Curve")):
            self._a_error("MAGNET_TEMPERATURE",path,"Temperature-dependent magnets require a temperature-dependent curve section.",source)
        read=0
        if mode==1:
            self._a_num(obj,"MAT_ID",path,source,">0",kind="int",required=True)
            self._a_num(obj,"COORD_ID",path,source,">=0",kind="int")
            read=self._a_num(obj,"READ_OPTION",path,source,"0,1",kind="int",default=0)
            self._a_num(obj,"CHECK_PERMEANCE",path,source,kind="number")
            if read==1:
                self.issue("incomplete","MAGNET_EXTERNAL_FILE",path,"External element magnetization data is not read by the static checker.",source)
                return
        rows=obj.get("data")
        if not isinstance(rows,list):return
        for i,raw in enumerate(rows):
            q=f"{path}.data[{i}]"
            part=self.obj(raw,q,source=source)
            if part is None:continue
            if mode in (0,1):
                self._a_num(part,"MAT_ID" if mode==0 else "ELEM_ID",q,source,">0",kind="int",required=True)
                self._a_vec(part,"MXYZ",q,source,required=True,size=3)
                if mode==0:
                    self._a_num(part,"COORD_ID",q,source,">=0",kind="int")
                    self._a_num(part,"CHECK_PERMEANCE",q,source,kind="number")
            elif mode in (4,5):
                self._a_num(part,"MAT_ID",q,source,">0",kind="int",required=True)
                self._a_num(part,"MU",q,source,">0",kind="number",required=True)
                if mode==4:
                    src="source/magnet/magnet_non_linear.c"
                    self._a_num(part,"TYPE",q,src,"0,1",kind="int",required=True)
                    self._a_num(part,"BH_MAGNET_CURVE_ID",q,src,">=0",kind="int")
                    inner=self._a_num(part,"INPUT_TYPE",q,src,kind="int",default=0)
                    uniform=inner==0
                    if inner is not None and inner!=0:self.issue("incomplete","MAGNET_INNER_MODE",q,"Distributed and other legacy inner modes remain deferred; their integer selector is checked only.",src)
                else:
                    src="property/temperature_depend/temperature_dependent_nonlinear.c"
                    self._a_num(part,"TYPE",q,src,">=0",kind="int")
                    self._a_num(part,"TEMP_DEPEND_BH_MAGNET_CURVE_ID",q,src,">0",kind="int",required=True)
                    uniform=True
                if uniform:
                    self._a_num(part,"COORD_ID",q,source,">=0",kind="int")
                    values=self._a_vec(part,"MXYZ",q,source,required=True,size=3)
                    self._a_nonzero_vector(values,q+".MXYZ",source)
                    self._a_num(part,"CHECK_PERMEANCE",q,source,kind="number")
                self.issue("incomplete","MAGNET_CURVE_REFERENCE",q,"Curve availability, material assignment and nonlinear magnet behavior remain unchecked.",source)
            else:self.issue("incomplete","MAGNET_DETAIL",path,"Nonuniform and external-file magnet branches are only partially checked.",source)

    def _a_origin_positive(self,values,path,source):
        if values is None:return
        for i,n in enumerate(values):
            if n is not None and ((i==0 and n!=0) or (i>0 and n<=0)):
                self._a_error("CURVE_VALUE",f"{path}[{i}]","The first value must be zero and subsequent values positive.",source)

    def _a_bh_data(self,obj,path,source,positive=False,magnet=False):
        part=self._a_obj(obj,"data",path,source,True)
        if part is None:return
        q=path+".data"
        # Ordinary BH uses key presence. Magnet tables use nonempty H/B
        # first and fall back to pairs when both arrays are empty.
        arrays=("H" in part or "B" in part)
        if magnet and arrays and part.get("H")==[] and part.get("B")==[]:arrays=False
        if arrays:
            h,b=self._a_pair(part,"H","B",q,source)
        else:
            rows=self._a_rows(part,"H_B",q,source,columns=2,minimum=2)
            h=[r[0] for r in rows if len(r)==2] if rows is not None else None
            b=[r[1] for r in rows if len(r)==2] if rows is not None else None
        if positive:
            self._a_origin_positive(h,q+".H",source)
            self._a_origin_positive(b,q+".B",source)

    def _audit_bh_all(self):
        source="property/B_H_curves.c"
        analysis=self.data.get("2_Analysis_Type",{})
        if isinstance(analysis,dict) and self._a_id(analysis.get("NON_LINEAR",0))==0:
            if any(k.startswith("20") for k in self.data):self.issue("incomplete","BH_INACTIVE","20_BH_Curve","Curve data is inactive in linear analysis and has not been validated.",source)
            return
        if "20_B_H_Curve" in self.data:self.issue("incomplete","BH_ALIAS","20_B_H_Curve","The product reader uses 20_BH_Curve; this alias remains unverified.",source)
        for name,magnet in (("20_BH_Curve",False),("20_4_Magnet_BH_Curve",True)):
            if name not in self.data:continue
            rows=self.arr(self.data[name],name,source=source)
            if rows is None:continue
            ids=set()
            for i,raw in enumerate(rows):
                p=f"{name}[{i}]"
                obj=self.obj(raw,p,source=source)
                if obj is None:continue
                key="BH_MAGNET_CURVE_ID" if magnet else "BH_CURVE_ID"
                ident=self._a_num(obj,key,p,source,">0",kind="int",required=True)
                if ident is not None and not magnet:
                    if ident in ids:self._a_error("DUPLICATE_ID",p+"."+key,"Duplicate BH curve ID.",source)
                    ids.add(ident)
                if magnet:self._a_num(obj,"ADD_EXTEND_POINT",p,source,"0,1",kind="int")
                if "data" not in obj and "encrypted_data" in obj and not magnet:
                    self.issue("incomplete","BH_ENCRYPTED",name,"Encrypted material data is not inspected.",source);continue
                self._a_bh_data(obj,p,source,positive=not magnet,magnet=magnet)
            if rows:self.issue("incomplete","BH_DETAIL",name,"Curve interpolation, material assignment and physical validity remain unverified.",source)
        for name in ("20_2_TempDepend_BH_Curve","20_5_TempDepend_Magnet_BH_Curve"):
            if name not in self.data:continue
            self._audit_temperature_bh(name,name.startswith("20_5"))
        name="20_3_Anisotropy2D_BH_Curve"
        if name in self.data:self._audit_bh_2d(name)

    def _audit_temperature_bh(self,name,magnet):
        source="property/temperature_depend/temperature_dependent_nonlinear.c"
        rows=self.arr(self.data[name],name,source=source)
        if rows is None:return
        for i,raw in enumerate(rows):
            p=f"{name}[{i}]"
            obj=self.obj(raw,p,source=source)
            if obj is None:continue
            typ=self._a_num(obj,"TYPE",p,source,"0,1",kind="int",required=True)
            temperatures=None
            if typ==0:
                curve=self._a_obj(obj,"BH_curve",p,source,True)
                if curve is None:continue
                q=p+".BH_curve"
                self._a_num(curve,"BH_CURVE_ID",q,source,">0",kind="int",required=True)
                temperatures=self._a_vec(curve,"TEMPERATURE",q,source,">0",required=True,minimum=2)
                data=self._a_obj(curve,"data",q,source,True)
                if data is not None:
                    z=q+".data"
                    h=self._a_vec(data,"H",z,source,required=True,minimum=2)
                    b=self._a_rows(data,"B",z,source,minimum=2)
                    self._a_origin_positive(h,z+".H",source)
                    if b is not None:
                        if temperatures is not None and len(b)!=len(temperatures):self._a_error("LENGTH",z+".B","One B curve per temperature is required.",source)
                        for j,values in enumerate(b):
                            if h is not None and len(values)!=len(h):self._a_error("LENGTH",f"{z}.B[{j}]","B row length must match H.",source)
                            self._a_origin_positive(values,f"{z}.B[{j}]",source)
            elif typ==1:
                self._a_num(obj,"CURVE_ID",p,source,">0",kind="int",required=True)
                curves=self._a_arr(obj,"BH_curve",p,source,True)
                temperatures=[]
                if curves is not None:
                    if len(curves)<2:self._a_error("LENGTH",p+".BH_curve","At least two temperature curves are required.",source)
                    for j,rawcurve in enumerate(curves):
                        q=f"{p}.BH_curve[{j}]"
                        curve=self.obj(rawcurve,q,source=source)
                        if curve is None:continue
                        self._a_num(curve,"BH_CURVE_ID",q,source,">0",kind="int",required=True)
                        temperatures.append(self._a_num(curve,"TEMPERATURE",q,source,">0",kind="number",required=True))
                        if magnet:self._a_num(curve,"ADD_EXTEND_POINT",q,source,"0,1",kind="int")
                        # TYPE=1 readers intentionally impose no H/B sign rule.
                        self._a_bh_data(curve,q,source)
            if temperatures is not None:
                for j in range(1,len(temperatures)):
                    a,b=temperatures[j-1],temperatures[j]
                    if a is not None and b is not None and b<=a:self._a_error("TEMPERATURE_ORDER",p,"Curve temperatures must increase strictly.",source)
            if not magnet:
                data=self._a_obj(obj,"temp_data",p,source,True)
                if data is not None:
                    q=p+".temp_data"
                    self._a_num(data,"HM",q,source,">0",required=True)
                    self._a_pair(data,"TEMPERATURE","BM",q,source,minimum=3)
                    self._a_vec(data,"BM",q,source,">0")
            self.issue("incomplete","TEMPERATURE_BH_DETAIL",name,"Temperature interpolation and material physics are not verified.",source)

    def _audit_bh_2d(self,name):
        source="property/B_H_curve2D.c"
        rows=self.arr(self.data[name],name,source=source)
        if rows is None:return
        for i,raw in enumerate(rows):
            p=f"{name}[{i}]"
            obj=self.obj(raw,p,source=source)
            if obj is None:continue
            self._a_num(obj,"BH_CURVE_ID",p,source,">0",kind="int",required=True)
            typ=self._a_num(obj,"TYPE",p,source,"0,1",kind="int",required=True)
            data=self._a_obj(obj,"data",p,source,True)
            if data is None or typ not in (0,1):continue
            q=p+".data"
            b=self._a_vec(data,"B",q,source,required=True,minimum=2)
            self._a_origin_positive(b,q+".B",source)
            first,second=("H_ROLLING","H_TRANSVERSE") if typ==0 else ("H_ABS","H_ANGLE")
            a=self._a_rows(data,first,q,source,minimum=2)
            c=self._a_rows(data,second,q,source,minimum=2)
            if a is not None and c is not None and len(a)!=len(c):self._a_error("LENGTH",q,"The two angle tables must match.",source)
            for key,values in ((first,a),(second,c)):
                if values is None:continue
                for j,row in enumerate(values):
                    if b is not None and len(row)!=len(b):self._a_error("LENGTH",f"{q}.{key}[{j}]","Every angle row must match B.",source)
                    for k,v in enumerate(row):
                        if v is None:continue
                        bad=(v!=0 if k==0 else (v<0 if typ==0 else v<=0)) if key==first else ((k==0 and v!=0) if typ==0 else (k>0 and not 0<=v<=90))
                        if bad:self._a_error("CURVE_VALUE",f"{q}.{key}[{j}][{k}]","Invalid anisotropic curve value.",source)
            self.issue("incomplete","BH_2D_DETAIL",name,"Fourier reconstruction and material physics remain unverified.",source)

    def _audit_print_settings(self):
        source="io/EMSInputJson.cpp:_readBlock11_Print_Output"
        root=self.data.get("11_Print_Output")
        if not isinstance(root,dict):return
        shared={}
        both="B_INTEG" in root and "COIL_FORCE" in root
        for name in ("B_INTEG","COIL_FORCE"):
            part=self._a_obj(root,name,"11_Print_Output",source)
            if part is None:continue
            p="11_Print_Output."+name
            normal={}
            options={"B_INTEG_WIDE":("0..3",1),"X_SYMMETRY":("-1..1",0),"Y_SYMMETRY":("-1..1",0),"Z_SYMMETRY":("-1..1",0),"ROTATIONAL_SYMMETRY":("",1),"INTEG_OPTION":("0,1",0),"INPUT_MESH":("0,1",0)}
            for key,(domain,default) in options.items():
                if both or key not in part or self._a_id(part.get(key)) is not None:
                    normal[key]=self._a_num(part,key,p,source,domain,kind="int",default=default)
                else:
                    self.issue("warning","TYPE",p+"."+key,"The optional integer value is ignored by the reader.",source)
                    normal[key]=default
            for key in ("B_INTEG_WIDE","ROTATIONAL_SYMMETRY"):
                if normal[key]==0:normal[key]=1
            if normal["INPUT_MESH"]==0:
                normal["POINTS"]=self._a_rows(part,"POINTS",p,source,columns=3) if "POINTS" in part else []
            for key in ("MAT_IDS","COIL_SERIES"):
                values=self._a_vec(part,key,p,source,">0") or []
                for i,n in enumerate(values):
                    if n is not None and (not float(n).is_integer() or n>2**31-1):self._a_error("MATERIAL_INTEGER",f"{p}.{key}[{i}]","Target IDs must be positive int32 values.",source)
                normal[key]=values
            if not normal["MAT_IDS"] and not normal["COIL_SERIES"]:self._a_error("INTEGRATION_TARGET",p,"At least one MAT_IDS or COIL_SERIES target is required.",source)
            shared[name]=normal
        if len(shared)==2:
            def unknown(v):
                if v is None:return True
                if isinstance(v,list):return any(unknown(x) for x in v)
                if isinstance(v,dict):return any(unknown(x) for x in v.values())
                return False
            if any(unknown(v) for v in shared.values()):
                self.issue("incomplete","INTEGRATION_EQUIVALENCE","11_Print_Output","Unresolved expressions prevent comparison of shared integration settings.",source)
            elif shared["B_INTEG"]!=shared["COIL_FORCE"]:
                self._a_error("INTEGRATION_CONFLICT","11_Print_Output","B_INTEG and COIL_FORCE must have identical effective settings.",source)
        force=self._a_obj(root,"FORCE_NODAL","11_Print_Output",source)
        if force is not None:
            p="11_Print_Output.FORCE_NODAL"
            self._a_num(force,"TYPE",p,source,"0..3",kind="int",required=True)
            if "FORCE_REGIONS" in force:
                rows=self._a_rows(force,"FORCE_REGIONS",p,source,domain=">0")
                if rows is not None:
                    for i,row in enumerate(rows):
                        if not row:self._a_error("EMPTY",f"{p}.FORCE_REGIONS[{i}]","A force region needs material IDs.",source)
                        for j,n in enumerate(row):
                            if n is not None and (not float(n).is_integer() or n>2**31-1):self._a_error("MATERIAL_INTEGER",f"{p}.FORCE_REGIONS[{i}][{j}]","Material IDs must be positive int32 values.",source)
            surface_ids=self._a_vec(force,"SURFACE_FORCE",p,source,">0")
            if surface_ids is not None:
                for i,n in enumerate(surface_ids):
                    if n is not None and (not float(n).is_integer() or n>2**31-1):self._a_error("MATERIAL_INTEGER",f"{p}.SURFACE_FORCE[{i}]","Material IDs must be positive int32 values.",source)
        flux=self._a_obj(root,"MAG_FLUX","11_Print_Output",source)
        if flux is not None:
            p="11_Print_Output.MAG_FLUX"
            if sum(k in flux for k in ("LOOP_NODES","LOOP_EDGES","SURFACES"))>1:self._a_error("FLUX_MODE",p,"Flux definitions must use one mode.",source)
            if "LOOP_NODES" in flux:
                rows=self._a_rows(flux,"LOOP_NODES",p,source,domain=">0",kind="expr_int")
                if rows is not None:
                    for i,row in enumerate(rows):
                        if len(row)<2:self._a_error("LOOP_LENGTH",f"{p}.LOOP_NODES[{i}]","At least two nodes are required.",source)
            for key in ("LOOP_EDGES","SURFACES"):
                ids=self._a_vec(flux,key,p,source,">0")
                if ids is not None:
                    for i,v in enumerate(ids):
                        if v is not None and (not float(v).is_integer() or v>2**31-1):self._a_error("MATERIAL_INTEGER",f"{p}.{key}[{i}]","A positive integer ID is required.",source)
        flux=self._a_obj(root,"CUR_FLUX","11_Print_Output",source)
        if flux is not None:
            p="11_Print_Output.CUR_FLUX"
            self._a_num(flux,"WRITE_OPTION",p,source,"0..2",kind="int")
            ids=self._a_vec(flux,"SURFACES",p,source,"!=0")
            if ids is not None:
                for i,v in enumerate(ids):
                    if v is not None and (not float(v).is_integer() or not -(2**31)<v<=2**31-1):self._a_error("MATERIAL_INTEGER",f"{p}.SURFACES[{i}]","A nonzero signed integer ID is required.",source)

        iron=self._a_obj(root,"IRON_LOSS","11_Print_Output",source)
        if iron is not None:
            typ=self._a_num(iron,"TYPE","11_Print_Output.IRON_LOSS",source,"-2,0,1,2,3",kind="int",required=True)
            if typ==1 and "CALC_B_MAX" in iron:
                for k,domain in (("FREQUENCY",">0"),("ALPHA",">=0"),("BETA",">=0"),("GAMMA",">=0")):
                    if k in iron and type(iron[k]) in (int,float):self._a_num(iron,k,"11_Print_Output.IRON_LOSS",source,domain,kind="number")
        if any(k in root for k in ("B_INTEG","COIL_FORCE","FORCE_NODAL","MAG_FLUX","IRON_LOSS")):
            self.issue("incomplete","PRINT_DETAIL","11_Print_Output","Output geometry, region assignment and physical results remain unverified.",source)
