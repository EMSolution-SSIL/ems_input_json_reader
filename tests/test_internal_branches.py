"""Synthetic tests of source-selected nonlinear magnets and coil element inputs."""
import copy
import unittest
from emso_input_checker import check_input
from test_input_checker import minimal_input

INTERNAL_CASES=[]
def add(name,data,valid=True):
    INTERNAL_CASES.append({"name":name,"data":copy.deepcopy(data),"valid":valid})

def base():
    d=minimal_input()
    d["0_Release_Number"]["RLS_NO"]="2026.09"
    return d

def coil(kind, **fields):
    d=base()
    d["17_Field_Source"]=[{"COIL":{"SERIES_ID":1,"data":[{"type":kind,**fields}]}}]
    return d

def magnet(mode=4,**fields):
    d=base()
    d["2_Analysis_Type"]["NON_LINEAR"]=1
    d["18_Time_Function"]=[{"TIME_ID":1,"OPTION":0,"C0":1,"TEXP":0}]
    part={"MAT_ID":1,"MU":1.05,"MXYZ":[0,0,1]}
    if mode==4:part["TYPE"]=0
    else:
        part["TEMP_DEPEND_BH_MAGNET_CURVE_ID"]=1
        d["20_5_TempDepend_Magnet_BH_Curve"]=[]
    part.update(fields)
    d["17_Field_Source"]=[{"MAGNET":{"SERIES_ID":1,"TIME_ID":1,"INPUT_TYPE":mode,"data":[part]}}]
    return d

for kind in ("LINE","LOOP","LOOP-","GCE","GCE-","FGCE","ARC","ARC-","FARC","BRICK","BRICK-","MESH-"):
    if kind=="LINE":fields={"XYZ0":[0,0,0],"D_XYZ":[0,0,1]}
    elif kind.startswith("LOOP"):fields={"RADIUS":1}
    elif kind in ("GCE","GCE-","FGCE"):
        fields={"S_XYZ":[0,0,0],"E_XYZ":[0,0,1]}
        if kind!="FGCE":fields.update(W1_XYZ=[1,0,0],W2_XYZ=[0,1,0])
    elif kind in ("ARC","ARC-","FARC"):
        fields={"XYZ":[0,0,0],"RADIUS":1,"PHI2":90}
        if kind!="FARC":fields.update(RADIAL_W=.1,AXIAL_W=.2)
    elif kind=="MESH-":fields={"MESH_ID":1}
    else:
        fields={f"{prefix}{i+1}_XYZ":[x,y,z] for prefix,z in (("S",0),("E",1)) for i,(x,y) in enumerate(((0,0),(1,0),(1,1),(0,1)))}
    if kind.endswith("-"):fields["INTEG"]={"INT_XYZ":[1,1,1]}
    d=coil(kind,**fields);add("coil_valid_"+kind.replace("-","_integrated"),d)
    if kind not in ("LINE",):
        bad=copy.deepcopy(d);bad["17_Field_Source"][0]["COIL"]["data"][0]["COORD_ID"]="0";add("coil_coord_type_"+kind.replace("-","_integrated"),bad,False)
    for key,value in fields.items():
        if key=="INTEG":
            bad=copy.deepcopy(d);del bad["17_Field_Source"][0]["COIL"]["data"][0]["INTEG"];add("coil_missing_integ_"+kind.replace("-","_integrated"),bad,False)
            for field,val in (("NDIV","1"),("INT_XYZ",[1,-1,1]),("INT_XYZ",[1,1])):
                bad=copy.deepcopy(d);bad["17_Field_Source"][0]["COIL"]["data"][0]["INTEG"][field]=val;add("coil_integ_"+str(len(INTERNAL_CASES)),bad,False)
        elif isinstance(value,list):
            bad=copy.deepcopy(d);bad["17_Field_Source"][0]["COIL"]["data"][0][key]=[0,0];add("coil_vector_length_"+str(len(INTERNAL_CASES)),bad,False)
        elif key in ("RADIUS","RADIAL_W","AXIAL_W"):
            bad=copy.deepcopy(d);bad["17_Field_Source"][0]["COIL"]["data"][0][key]=0;add("coil_required_positive_"+str(len(INTERNAL_CASES)),bad,False)
add("line_zero_direction",coil("LINE",XYZ0=[0,0,0],D_XYZ=[0,0,0]),False)
add("line_ignored_coordinate",coil("LINE",XYZ0=[0,0,0],D_XYZ=[0,0,1],COORD_ID="unused"))
add("gce_identical_endpoints",coil("GCE",S_XYZ=[0,0,0],E_XYZ=[0,0,0],W1_XYZ=[1,0,0],W2_XYZ=[0,1,0]),False)
add("gce_zero_width",coil("GCE",S_XYZ=[0,0,0],E_XYZ=[0,0,1],W1_XYZ=[0,0,0],W2_XYZ=[0,1,0]),False)
add("arc_equal_angles",coil("FARC",XYZ=[0,0,0],RADIUS=1,PHI1=90,PHI2=90),False)
add("loop_zero_width_allowed",coil("LOOP",RADIUS=1,RADIAL_W=0,AXIAL_W=0))
for mode in (4,5):
    add("magnet_valid_"+str(mode),magnet(mode))
    for key,val in (("MU",0),("MU",-1),("MU","1"),("MAT_ID",0),("MXYZ",[0,0,0]),("MXYZ",[0,1]),("COORD_ID","0"),("CHECK_PERMEANCE","0")):
        add("magnet_field_"+str(mode)+"_"+str(len(INTERNAL_CASES)),magnet(mode,**{key:val}),False)
    d=magnet(mode);d["2_Analysis_Type"]["NON_LINEAR"]=0;add("magnet_requires_nonlinear_"+str(mode),d,False)
for val,valid in ((-1,True),(0,True),(1,True),(2,True),(1.0,True),("1",False),(True,False),(1.5,False)):
    d=magnet(INPUT_TYPE=val);part=d["17_Field_Source"][0]["MAGNET"]["data"][0]
    if valid and val!=0:del part["MXYZ"]
    add("magnet_inner_integer_"+str(len(INTERNAL_CASES)),d,valid)
for val,valid in ((-1,False),(0,True),(1,True),(2,False),("1",False)):
    add("magnet_nonlinear_type_"+str(len(INTERNAL_CASES)),magnet(TYPE=val),valid)
for val,valid in ((-1,False),(0,True),(9,True),("1",False),(True,False)):
    add("magnet_temperature_type_"+str(len(INTERNAL_CASES)),magnet(5,TYPE=val),valid)
for key in ("TYPE","MU","MAT_ID"):
    d=magnet();del d["17_Field_Source"][0]["MAGNET"]["data"][0][key];add("magnet_missing_"+key,d,False)
d=magnet(5);del d["17_Field_Source"][0]["MAGNET"]["data"][0]["TEMP_DEPEND_BH_MAGNET_CURVE_ID"];add("magnet_missing_temperature_curve",d,False)
d=magnet(5);del d["20_5_TempDepend_Magnet_BH_Curve"];add("magnet_requires_temperature_section",d,False)


for fields,valid in (({},False),({"READ_OPTION":0},True),({"READ_OPTION":2},False),({"READ_OPTION":"0"},False),({"READ_OPTION":1,"MAT_ID":1,"MXYZ":[0,0,0]},True),({"READ_OPTION":1,"MXYZ":[0,0,1]},False),({"READ_OPTION":1,"MAT_ID":1,"MXYZ":[0,0]},False)):
    add("coil_exmag_"+str(len(INTERNAL_CASES)),coil("EXMAG",**fields),valid)
for fields,valid in (({"MAT_ID":1,"data":[{"ELEM_ID":1,"MXYZ":[0,0,1]}]},True),({"data":[{"ELEM_ID":1,"MXYZ":[0,0,1]}]},False),({"MAT_ID":1,"READ_OPTION":1,"NO_ELEMS":1},True),({"MAT_ID":1,"READ_OPTION":"1","NO_ELEMS":1},False),({"MAT_ID":1,"READ_OPTION":0,"data":[{"ELEM_ID":0,"MXYZ":[0,0,1]}]},False)):
    d=base();d["18_Time_Function"]=[{"TIME_ID":1,"OPTION":0,"C0":1,"TEXP":0}]
    d["17_Field_Source"]=[{"MAGNET":{"SERIES_ID":1,"TIME_ID":1,"INPUT_TYPE":1,**fields}}]
    add("distributed_magnet_"+str(len(INTERNAL_CASES)),d,valid)


for part,valid in (({"MAT_IDS":[3],"SMAT_ID":101},True),({"MAT_IDS":[3,4],"SMAT_ID":101,"MAT_ID":"ignored"},True),({"MAT_ID":3,"SMAT_ID":101},False),({"MAT_IDS":[],"SMAT_ID":101},False),({"MAT_IDS":[3],"SMAT_ID":0},False),({"MAT_IDS":[3],"SMAT_ID":"101"},False),({"MAT_IDS":[3]},False)):
    d=base();d["17_Field_Source"]=[{"PHICOIL":{"SERIES_ID":1,"data":[part]}}]
    add("phicoil_material_array_"+str(len(INTERNAL_CASES)),d,valid)

class InternalBranchTests(unittest.TestCase):pass
def make(case):
    def test(self):
        before=copy.deepcopy(case["data"]);r=check_input(case["data"])
        errors=[(d.path,d.code) for d in r.diagnostics if d.severity=="error"]
        self.assertEqual(not errors,case["valid"],str(errors))
        self.assertEqual(before,case["data"])
    return test
for case in INTERNAL_CASES:setattr(InternalBranchTests,"test_"+case["name"],make(case))
