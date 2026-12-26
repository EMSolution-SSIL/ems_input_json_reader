"""Synthetic regression cases for adopted input-reader constraints."""
from __future__ import annotations
import copy
import unittest
from emso_input_checker import check_input
from test_input_checker import minimal_input

CASE_BOOK=[]
def base(ac=False):
    d=minimal_input(ac=ac);d["0_Release_Number"]["RLS_NO"]="2026.09";return d
def add(name,data,valid=True,exception=False):
    CASE_BOOK.append({"name":name,"data":copy.deepcopy(data),"valid":valid,"exception":exception})
def put(d,path,value):
    at=d
    for k in path[:-1]:
        if isinstance(at,list):
            while len(at)<=k:at.append({})
            at=at[k]
        else:at=at.setdefault(k,{})
    at[path[-1]]=value
    return d
def mat(mag=None,electric=None):
    d=base();m={"MAT_ID":1,"POTENTIAL":0,"MagneticProperty":{"MU":1} if mag is None else mag}
    if electric is not None:m["ElectricProperty"]=electric
    d["16_Material_Properties"]["16_1_3D_Element_Properties"]=[m];return d
def surface(kind="THIN_CONDUCTOR",value=None):
    d=base();d["16_Material_Properties"]["16_2_2D_Element_Properties"]=[{"SMAT_ID":1,kind:{"THICKNESS":.001,"SIGMA":10} if value is None else value}];return d
def time_case(v):
    d=base();d["18_Time_Function"]=[v];return d
def net(entries):
    d=base();d["17_Field_Source"]=[{"NETWORK":{"REGION_FACTOR":1,"data":entries}}];return d
def dyn(value=None):
    obj={"INITIAL_POSITION":0,"LOWER_LIMIT":-999,"UPPER_LIMIT":999,"MASS":1,"FORCE_INTEGRATION_REGION":{"MOTION_TYPE":1}}
    if value:obj.update(value)
    return time_case({"TIME_ID":1,"OPTION":3,"DYNAMIC":obj})
def periodic(rows):
    d=base();d["14_Periodic_Boundary_Conditions"]={"PERIODIC_CONDITION":rows};return d
def movement(types):
    d=base();d["19_Motion"]=[{"type":t,"motion_data":{"MOTION_ID":i+1},"POSITIONS":[0,1]} for i,t in enumerate(types)];return d
def circuit():
    d=base()
    d["17_Field_Source"]=[{"COIL":{"SERIES_ID":1,"data":[{"type":"UNIF","B_XYZ":[0,0,1]}]}},{"CIRCUIT":{"SERIES_IDS":[1],"INDUCTANCE_MATRIX":{"IN_IND":2},"RESISTANCE_MATRIX":{"IN_RES":2},"CONNECTION_MATRIX":{"IN_CON":1},"POWER_SUPPLIES":[{"PS_ID":1,"TYPE":1,"TIME_ID":0}]}}]
    return d
def temp_curve(typ=0,magnet=False):
    name="20_5_TempDepend_Magnet_BH_Curve" if magnet else "20_2_TempDepend_BH_Curve"
    obj={"TYPE":typ}
    if typ==0:obj["BH_curve"]={"BH_CURVE_ID":1,"TEMPERATURE":[20,100],"data":{"H":[0,1],"B":[[0,1],[0,.9]]}}
    else:
        obj["CURVE_ID"]=1
        obj["BH_curve"]=[{"BH_CURVE_ID":i+1,"TEMPERATURE":t,"data":{"H":[-1,1],"B":[-1,1]}} for i,t in enumerate((20,100))]
    if not magnet:obj["temp_data"]={"HM":1,"TEMPERATURE":[-1,-2,0],"BM":[1,1,1]}
    d=base();d["2_Analysis_Type"]["NON_LINEAR"]=1;d[name]=[obj];return d,name
# Root scalar compatibility and type checks.
for name,v,valid in (("zero",0,True),("real",1.0,True),("bool",True,False),("text","1",False),("overflow",2**31,False)):
    add("analysis_int_"+name,put(base(),("2_Analysis_Type","STATIC"),v),valid)
for name,v,valid in (("good",1e-6,True),("text","1e-6",False),("bool",True,False),("zero",0,False)):
    add("convergence_"+name,put(base(),("5_Convergence_Conditions","ICCG_CONV"),v),valid)
add("optional_ignored_gauge_type",put(base(),("3_Potential_Gauge_Conditions","TREE_GAUGE"),"unused"))
for n,v in (("fraction",1.5),("zero",0),("large",2**31)):
    add("step_count_"+n,put(base(),("8_Calculation_Step","NO_STEPS"),[v]),False)
add("step_count_expression",put(base(),("8_Calculation_Step","NO_STEPS"),["1+1"]))
for n,v,valid in (("negative",-1,False),("zero",0,True),("one",1,False)):
    d=base();d["8_Calculation_Step"].update(NO_STEPS=[2,2],DELTA_TIME=[.1,.1],CYCLE=v);add("step_cycle_"+n,d,valid)
for v,valid in ((1,True),(2,False),(3,True)):
    d=base();d["8_Calculation_Step"]["TP_EEC"]={"N_CORRECT":1,"TP_EEC_OPTION":v,**({"SOURCE_CORRECTION":1,"FUNDAMENTAL_FREQUENCY":50,"MAT_IDS_IN_PHASE":[[1],[2],[3]]} if v==3 else {})};add("tp_option_"+str(v),d,valid)
for n,v,valid in (("nine","123456789",True),("ten","1234567890",False),("nul","2026\\0.09".replace("\\0","\0"),False)):
    add("release_"+n,put(base(),("0_Release_Number","RLS_NO"),v),valid)
add("post_format_wrong_section",put(base(),("10_1_Input_Files","POST_DATA_FILE"),0),False)
for v,valid in ((13,True),(14,False),(15,True),(0.0,True)):
    add("mesh_format_"+str(v).replace(".","_"),put(base(),("10_1_Input_Files","INPUT_MESH_FILE"),v),valid)
for v,valid in ((1.99,False),(2,True),(2.01,True)):
    add("thin_criterion_"+str(v).replace(".","_"),put(base(),("16_Material_Properties","THIN_CRITERION"),v),valid)
# Volumetric and surface materials.
for v,valid in ((.5,True),(1,True),(0,False),(-1,False)):
    add("linear_mu_"+str(v).replace(".","_"),mat({"MU":v}),valid)
    add("linear_eps_"+str(v).replace(".","_"),mat(electric={"permittivity":{"EPS":v}}),valid)
for v,valid in ((-.01,False),(0,True),(1,True),(1.01,False)):
    add("packing_"+str(v).replace(".","_"),mat({"MU":1,"PACKING":{"PACKING_FACTOR":v}}),valid)
d=surface("GAP_ELEMENT",{"THICKNESS":0,"MU":1});d["16_Material_Properties"]["16_1_3D_Element_Properties"]=[{"MAT_ID":1,"MagneticProperty":{"MU":1}}];add("volume_and_surface_ids_separate",d)
for n,v,valid in (("missing",None,False),("zero",0,False),("positive",10,True),("negative",-10,True)):
    d=surface()
    if v is None:del d["16_Material_Properties"]["16_2_2D_Element_Properties"][0]["THIN_CONDUCTOR"]["SIGMA"]
    else:d["16_Material_Properties"]["16_2_2D_Element_Properties"][0]["THIN_CONDUCTOR"]["SIGMA"]=v
    if v is not None and v<0:d["16_Material_Properties"]["16_2_2D_Element_Properties"][0]["THIN_CONDUCTOR"]["SIGMA_XYZ"]={"COORD_ID":0,"FACTOR_XYZ":[1,1,1]}
    add("thin_sigma_"+n,d,valid)
for k,v,valid in (("COORD_ID",0,True),("COORD_ID",-1,False),("FACTOR_XYZ",[1,2,3],True),("FACTOR_XYZ",[1,2],False),("FACTOR_XYZ",[1,-1,1],False)):
    d=surface(value={"THICKNESS":.001,"SIGMA":-10});a={"COORD_ID":0,"FACTOR_XYZ":[1,2,3]};a[k]=v
    d["16_Material_Properties"]["16_2_2D_Element_Properties"][0]["THIN_CONDUCTOR"]["SIGMA_XYZ"]=a
    add("thin_anisotropy_"+k+"_"+str(len(CASE_BOOK)),d,valid)
for key,values in (("GAP_ELEMENT",(("MU",.5,False),("MU",2,True),("THICKNESS",-1,False))),("SHELL_COIL",(("SIGMA",-1,False),("SIGMA",0,True),("SIGMA",10,True)))):
    for field,v,valid in values:
        part={"THICKNESS":.1};part[field]=v;add(key.lower()+"_"+field+"_"+str(v),surface(key,part),valid)
d=surface();d["16_Material_Properties"]["16_2_2D_Element_Properties"][0]["GAP_ELEMENT"]={};add("surface_two_types",d,False)
d=mat({"MU":1,"MU_COMPLEX":{"MU_Re":-2,"MU_Im":-3}});d["2_Analysis_Type"]["AC"]=1;d["8_2_Calculation_Frequency"]={"FREQUENCY":1,"INITIAL_PHASE":0,"PHASE_INTERVAL":10};add("signed_complex_mu",d)
# Time-function options, including intentional missing-state distinctions.
for key in ("TEXP","TCYCLE"):
    for v,valid in ((-1,False),(0,True),(1,True)):
        data={"TIME_ID":1,"OPTION":0,"C0":1,"TEXP":0};data[key]=v;add("wave_"+key+"_"+str(v),time_case(data),valid)
for pair,valid in (({"TIME":[0,1],"VALUE":[1,2]},True),({"TIME":[0],"VALUE":[1]},False),({"TIME":[0,1],"VALUE":[1]},False),({"TIME":[0,0],"VALUE":[1,2]},True)):
    add("time_table_"+str(len(CASE_BOOK)),time_case({"TIME_ID":1,"OPTION":1,**pair}),valid)
for key in ("C0","TEXP"):
    o={"TIME_ID":1,"OPTION":0,"C0":1,"TEXP":0};del o[key];add("wave_missing_"+key,time_case(o),False)
add("ac_time_missing_period_transient",time_case({"TIME_ID":1,"OPTION":2,"AMPLITUDE":1}),False)
d=base(ac=True);d["18_Time_Function"]=[{"TIME_ID":1,"OPTION":2,"AMPLITUDE":1}];add("ac_time_global_frequency",d)
for v,valid in (("",False),(1,False),("sin(t)",True)):
    add("equation_"+str(len(CASE_BOOK)),time_case({"TIME_ID":1,"OPTION":11,"MATH_EQ":v}),valid)
add("forward_time_force_reference",put(dyn({"TIME_CONST_FORCE":2}),("18_Time_Function",),[{"TIME_ID":1,"OPTION":3,"DYNAMIC":{"INITIAL_POSITION":0,"LOWER_LIMIT":-999,"UPPER_LIMIT":999,"MASS":1,"TIME_CONST_FORCE":2,"FORCE_INTEGRATION_REGION":{"MOTION_TYPE":1}}},{"TIME_ID":2,"OPTION":0,"C0":1,"TEXP":0}]))
d=dyn();del d["18_Time_Function"][0]["DYNAMIC"]["MASS"];add("dynamic_missing_mass",d,False)
for key,v in (("MASS",0),("POSITION_ERROR",-1),("LOWER_REFLECTION",2),("LOWER_LIMIT",1),("UPPER_LIMIT",-1)):
    add("dynamic_invalid_"+key,dyn({key:v}),False)
d=dyn({"POSITION_DEPEND_MASS":{"POSITION":[0,0],"MASS":[1,2]}});del d["18_Time_Function"][0]["DYNAMIC"]["MASS"];add("mass_discontinuity_policy_hold",d,True,True)
for entry,valid in (({"LinearSpring":{}},True),({"LinearSpring":{},"NonlinearSpring":{}},False),({"NonlinearSpring":{"POSITION":[0,1],"FORCE":[0,1]}},True),({"NonlinearSpring":{"POSITION":[0,0],"FORCE":[0,1]}},False)):
    add("spring_"+str(len(CASE_BOOK)),dyn({"SPRING":[entry]}),valid)
for entry,valid in (({"AnalysisInput":{}},True),({"PositionFunction":{"POSITION":[0,1],"C1":[1,1]}},True),({"VelocityFunction":{"VELOCITY":[0,1],"FORCE":[1]}},False)):
    add("damper_"+str(len(CASE_BOOK)),dyn({"DAMPER":[entry]}),valid)
d=dyn({"FORCE_INTEGRATION_REGION":{"MOTION_TYPE":0,"MAT_IDS":[]}});add("force_region_explicit_empty",d,False)
d=dyn({"FORCE_INTEGRATION_REGION":{"MOTION_TYPE":0,"MAT_IDS":[1]}});d["16_Material_Properties"]["16_1_3D_Element_Properties"]=[{"MAT_ID":1,"MagneticProperty":{"MU":1}}];add("force_region_known_id",d)
d=copy.deepcopy(d);d["18_Time_Function"][0]["DYNAMIC"]["FORCE_INTEGRATION_REGION"]["MAT_IDS"]=[2];add("force_region_unknown_id",d,False)
# Motion and periodic boundary combinations.
add("motion_coil_deform",movement(["COIL_MOTION","DEFORM_MOTION"]))
add("motion_slide_deform",movement(["SLIDE_MOTION","DEFORM_MOTION"]))
add("motion_conflict",movement(["COIL_MOTION","SLIDE_MOTION"]),False)
for rows,valid in (([],False),([{"CYCLIC":5}],False),([{"CYCLIC":2,"ANGLE":90}],True),([{"CYCLIC":2,"ANGLE":90,"MESH_NO":1}],False),([{"CYCLIC":2,"ANGLE":90},{"CYCLIC":2,"ANGLE":90,"MESH_NO":2}],True),([{"CYCLIC":2,"ANGLE":90,"SYMMETRY":"0"}],False)):
    add("periodic_"+str(len(CASE_BOOK)),periodic(rows),valid)
add("periodic_zero_legacy_tolerance",periodic([{"CYCLIC":0}]),True,True)
for div,valid in (([1],True),([1.5],False),([],False)):
    d=periodic([{"CYCLIC":1,"DXYZ":[1,0,0],"SLIDE_CONDITION":[{"SLIDE_NDIV":1,"SLIDE_MAT_ID":1,"LINE_INPUT":{"START_END_XYZ":[[0,0,0,1,0,0]],"DIVISION":div}}]}]);add("slide_division_"+str(len(CASE_BOOK)),d,valid)
# Network headers, element shapes, references and input order.
for field,v,valid in (("REGION_FACTOR",0,True),("REGION_FACTOR",.5,True),("REGION_FACTOR",-1,False),("REGION_PARALLEL",-2,True),("REGION_PARALLEL",0,True),("REGION_PARALLEL","1",False)):
    d=net([]);d["17_Field_Source"][0]["NETWORK"][field]=v;add("network_"+field+"_"+str(v),d,valid)
r={"type":"R","ID":1,"START":1,"END":2,"RESISTANCE":1}
for key,v,valid in (("ID",0,False),("ID",1.0,True),("START",2,False),("END",0,False),("RESISTANCE",-1,False)):
    item=copy.deepcopy(r);item[key]=v;add("network_r_"+key+"_"+str(v),net([item]),valid)
add("network_missing_resistance",net([{k:v for k,v in r.items() if k!="RESISTANCE"}]),False)
add("network_duplicate_ids",net([r,{**r,"START":2,"END":3}]),False)
l1={"type":"L","ID":1,"START":1,"END":2,"INDUCTANCE":1};l2={**l1,"ID":2,"START":2,"END":3}
m={"type":"M","ID":1,"L1_ID":1,"L2_ID":2,"MUTUAL_INDUCTANCE":.1}
add("mutual_own_id_not_registered",net([l1,l2,m]))
add("mutual_forward_reference",net([m,l1,l2]),False)
add("mutual_same_reference",net([l1,l2,{**m,"L2_ID":1}]),False)
t={"type":"TABLE","data":[{"TABLE_ID":1,"CURRENT":[0,1],"VOLTAGE":[0,1]}]}
tab={"type":"TAB","ID":1,"START":1,"END":2,"TABLE_ID":1}
add("table_before_tab",net([t,tab]));add("tab_forward_reference",net([tab,t]),False)
d=net([{**r,"type":"SWITCH","ON_RES":2,"OFF_RES":1,"ON_TIME":[0],"OFF_TIME":[1]}]);add("switch_resistance_order",d,False)
d=circuit();add("circuit_matrix_omission_mode2",d)
d=circuit();d["17_Field_Source"][1]["CIRCUIT"]["INDUCTANCE_MATRIX"]={"IN_IND":0,"MATRIX":[]};add("circuit_matrix_missing_row",d,False)
d=circuit();d["17_Field_Source"][1]["CIRCUIT"]["RESISTANCE_MATRIX"]={"IN_RES":1,"MATRIX":[.5]};add("circuit_diagonal_matrix",d)
d=circuit();d["17_Field_Source"][1]["CIRCUIT"]["POWER_SUPPLIES"][0]["INITIAL_CURRENT"]="999";add("circuit_current_string",d,False)
# Shared integration settings and curve data.
for b,c,valid in (({"MAT_IDS":[1]},{"MAT_IDS":[1],"B_INTEG_WIDE":0,"ROTATIONAL_SYMMETRY":0},True),({"MAT_IDS":[1]},{"MAT_IDS":[2]},False),({"MAT_IDS":[1],"INPUT_MESH":1,"POINTS":"unused"},{"MAT_IDS":[1],"INPUT_MESH":1},True),({"MAT_IDS":[1],"POINTS":[[0,0,0]]},{"MAT_IDS":[1],"POINTS":[[1,0,0]]},False)):
    d=base();d["11_Print_Output"]={"B_INTEG":b,"COIL_FORCE":c};add("integration_"+str(len(CASE_BOOK)),d,valid)
for data,valid in (({"H":[0,1],"B":[0,1]},True),({"H":[1,2],"B":[0,1]},False),({"H":[0],"B":[0]},False),({"H_B":[[0,0],[1,1]]},True),({"H":[0,1],"B":[0]},False)):
    d=base();d["2_Analysis_Type"]["NON_LINEAR"]=1;d["20_BH_Curve"]=[{"BH_CURVE_ID":1,"data":data}];add("bh_"+str(len(CASE_BOOK)),d,valid)
for magnet in (False,True):
    for typ in (0,1):
        d,key=temp_curve(typ,magnet);add("temp_bh_valid_"+str(magnet)+"_"+str(typ),d)
        if typ==0:
            d[key][0]["BH_curve"]["data"]["H"]=[0,-1];add("temp_bh_negative_"+str(magnet),d,False)
        else:
            d[key][0]["BH_curve"][1]["TEMPERATURE"]=20;add("temp_bh_equal_temperature_"+str(magnet),d,False)

add("thin_negative_requires_anisotropy",surface(value={"THICKNESS":.1,"SIGMA":-1}),False)
d=base();d["20_BH_Curve"]=[{"data":{"H":[9],"B":[]}}];add("linear_ignores_bh_data",d)
for key,value,valid in (("PHASE_INTERVAL",None,False),("PHASE_INTERVAL",0,False),("PHASE_INTERVAL","10",False),("INITIAL_PHASE","0",False),("LAST_PHSE",-1,False),("PHASE_INTERVAL",10,True),("NO_CALCULATION_POINTS",-1,False)):
    d=base(ac=True)
    if value is None:del d["8_2_Calculation_Frequency"][key]
    else:d["8_2_Calculation_Frequency"][key]=value
    add("ac_phase_"+str(len(CASE_BOOK)),d,valid)
for rows,valid in (([{"CYCLIC":1}],False),([{"CYCLIC":1,"DXYZ":[1,0,0]}],True),([{"CYCLIC":1,"DXYZ":[1,1,0]}],False),([{"CYCLIC":2,"ANGLE":180}],False),([{"CYCLIC":2,"ANGLE":180,"SEPERATE_ANGLE":90}],True),([{"CYCLIC":4,"DXYZ":[0,0,1],"PITCH":-1}],True),([{"CYCLIC":4,"DXYZ":[0,0,1],"PITCH":0}],False)):
    add("periodic_geometry_"+str(len(CASE_BOOK)),periodic(rows),valid)
for values,valid in ((None,False),([],False),([[1],[2],[3]],True),([[1,2],[3],[4]],False),([[1],[0],[3]],False)):
    d=base();tp={"N_CORRECT":1,"TP_EEC_OPTION":3,"SOURCE_CORRECTION":1,"FUNDAMENTAL_FREQUENCY":50}
    if values is not None:tp["MAT_IDS_IN_PHASE"]=values
    d["8_Calculation_Step"]["TP_EEC"]=tp;add("tp_phase_"+str(len(CASE_BOOK)),d,valid)
for key,value,valid in (("FFT_TYPE",0,True),("FFT_TYPE",2,False),("FREQUENCY",0,False),("FREQUENCY","50",False),("ORDERS",[1,-2],True),("ORDERS",[0],False),("PHASE_INTERVAL",0,False),("LAST_PHSE",-1,False)):
    d=base();d["9_Output_Step"]["OUTPUT_STEP_SET"]=[[1,2,3]]
    fft={"FFT_TYPE":1,"FREQUENCY":50,"INITIAL_PHASE":0,"LAST_PHSE":360,"PHASE_INTERVAL":10};fft[key]=value
    d["10_2_Output_Files"]={"POST_FFT":fft};add("post_fft_"+str(len(CASE_BOOK)),d,valid)


for key in ("INITIAL_STEP","DATA_TYPE","MULTI","OUTPUT_STEP_NO"):
    add("initial_type_"+key,put(base(),("7_Initial_Conditions",key),"1"),False)
add("output_mats_type",put(base(),("10_2_Output_Files","OUTPUT_MATS"),{"TYPE":"0","OUTPUT_MAT_IDS":[1]}),False)
for entry,valid in (({},False),({"type":"UNIF","B_XYZ":[0,0,1]},True),({"type":"UNIF","B_XYZ":[0,0]},False),({"type":"UNIF","B_XYZ":[0,0,1],"A_FORM":3},False),({"type":"DIPO","DBZDX":1.5},True),({"type":"DIPO","A_FORM":1.5},True),({"type":"MESH","MESH_ID":0},False)):
    d=base();d["17_Field_Source"]=[{"COIL":{"SERIES_ID":1,"data":[entry]}}];add("coil_element_"+str(len(CASE_BOOK)),d,valid)
for key,value,valid in (("COORD_ID",0,False),("TYPE",1.0,True),("EX_XYZ",[1,0],False),("COORD_ID",True,False)):
    part={"COORD_ID":1,"TYPE":1,"XYZ0":[0,0,0],"EX_XYZ":[1,0,0],"EZ_XYZ":[0,0,1]};part[key]=value
    d=base();d["12_Geometry"]["COORDINATE"]=[part];add("coordinate_"+str(len(CASE_BOOK)),d,valid)
for typ in ("COIL_MOTION","DEFORM_MOTION"):
    d=movement([typ]);d["19_Motion"][0]["motion_data"]["COORD_ID"]="0";add("motion_coord_type_"+typ,d,False)
d=base();d["8_Calculation_Step"]["TP_EEC"]={"N_CORRECT":1,"TP_EEC_OPTION":3,"MAT_IDS_IN_PHASE":[[1],[2],[3]]};add("tp_potential_requires_slide",d,False)


for kind,part,valid in (("ELMCUR",{"MAT_ID":1,"IN_SURFACE":1,"OUT_SURFACE":6},True),("ELMCUR",{"MAT_ID":1,"IN_SURFACE":0,"OUT_SURFACE":6},False),("SDEFCOIL",{"MAT_ID":1,"SMAT_IDS":[1,2,3,4]},True),("SDEFCOIL",{"MAT_ID":1,"SMAT_IDS":[1,2]},False),("PHICOIL",{"MAT_ID":1,"SMAT_ID":0},False)):
    d=base();d["17_Field_Source"]=[{kind:{"SERIES_ID":1,"data":[part]}}];add("source_shape_"+str(len(CASE_BOOK)),d,valid)
for ids,sigma,valid in (([1],[1],True),([1,2],[1],False),([1],[0],False)):
    d=base();d["17_Field_Source"]=[{"DCCURR":{"SERIES_ID":1,"MAT_IDS":ids,"SIGMA":sigma,"SMAT_ID":1}}];add("dc_shape_"+str(len(CASE_BOOK)),d,valid)
for kind in ("SUFCUR","SUFCUR2"):
    for current,valid in ((0,False),(1,True)):
        d=base();d["2_Analysis_Type"]["STEADY_CURRENT"]=current
        d["17_Field_Source"]=[{kind:{"SERIES_ID":1,"SMAT_ID":1,"data":[{"SMAT_ID":1,"MAT_IDS":[1]}]}}];add("surface_current_"+kind+str(current),d,valid)
for key,value,valid in (("LOOP_NODES",[[1]],False),("LOOP_NODES",[[1,2]],True),("SURFACES",[0],False),("LOOP_EDGES",[-1],False)):
    add("mag_flux_shape_"+str(len(CASE_BOOK)),put(base(),("11_Print_Output","MAG_FLUX"),{key:value}),valid)
for v,valid in ((-1,True),(0,False),(1,True),(1.5,False)):
    add("cur_flux_direction_"+str(len(CASE_BOOK)),put(base(),("11_Print_Output","CUR_FLUX"),{"SURFACES":[v]}),valid)
add("tp_frequency_missing",put(base(),("8_Calculation_Step","TP_EEC"),{"N_CORRECT":1,"TP_EEC_OPTION":3,"SOURCE_CORRECTION":1,"MAT_IDS_IN_PHASE":[[1],[2],[3]]}),False)


def block_case(ratio=0,count=-2,value=None):
    d=base();d["10_1_Input_Files"].update(INPUT_MESH_FILE=0,MESHLESS=0)
    block={"RATIO_TYPE":ratio}
    for axis in "XYZ":
        for key,v in zip(("AIR_LOWER","MAT_LOWER","MAT_UPPER","AIR_UPPER"),(0,1,2,3)):block[axis+"_"+key]=v
        for suffix in ("AIR_LOWER","MAT","AIR_UPPER"):block[axis+"DIV_"+suffix]=1
    block["XDIV_MAT"]=count
    if value is not None:block["XDIV_MAT_DIVISION"]=value
    d["15_Block_Mesh_Generation"]=block
    return d
for ratio,count,value,valid in ((0,-2,[1,2],True),(0,-2,[1,0],False),(0,-2,[1],False),(1,-2,2,True),(1,-2,0,False),(1,-2,[1,2],False)):
    add("block_ratio_"+str(len(CASE_BOOK)),block_case(ratio,count,value),valid)
d=block_case(1,-2);d["15_Block_Mesh_Generation"]["DIVISION_POW_RATIO"]=2;add("block_shared_ratio",d)
d=block_case(1,-2,2);d["15_Block_Mesh_Generation"]["RATIO_TYPE"]="1";add("block_bad_option_type",d,False)
for part,valid in (({"VELOCITY":0,"REGULAR_NDIV":1,"REGULAR_MAT_IDS":[1]},True),({"REGULAR_NDIV":1,"REGULAR_MAT_IDS":[1]},False),({"VELOCITY":0,"REGULAR_NDIV":0,"REGULAR_MAT_IDS":[1]},False),({"VELOCITY":0,"REGULAR_NDIV":1,"REGULAR_MAT_IDS":[]},False)):
    d=periodic([{"CYCLIC":1,"DXYZ":[1,0,0]}]);d["2_Analysis_Type"]["STEADY_CURRENT"]=1
    d["14_2_Regular_Mesh_Condition_for_STEADY_CURRENT"]=[part];add("regular_mesh_"+str(len(CASE_BOOK)),d,valid)
add("flux_fraction_id",put(base(),("11_Print_Output","MAG_FLUX"),{"SURFACES":[1.5]}),False)


add("thin_positive_anisotropy_shape",surface(value={"THICKNESS":.1,"SIGMA":10,"SIGMA_XYZ":{"COORD_ID":0,"FACTOR_XYZ":[1,2]}}),False)
d=base();d["17_Field_Source"]=[{"DCCURR":{"SERIES_ID":1,"data":{"MAT_IDS":[1],"SIGMA":[1],"SMAT_ID":1}}}];add("dc_nested_data_not_product_format",d,False)
d=base();d["2_Analysis_Type"]["STEADY_CURRENT"]=1;d["17_Field_Source"]=[{"SUFCUR2":{"SERIES_ID":1,"data":[{"SMAT_ID":1}]}}];add("sufcur2_missing_materials",d,False)


for key in ("is_RIGID","is_DEFORM"):
    for value,valid in ((0,True),(1,True),(2,True),(-1,False),("2",False),(True,False)):
        d=movement(["DEFORM_MOTION"])
        d["16_Material_Properties"]["16_1_3D_Element_Properties"]=[{"MAT_ID":1,"MagneticProperty":{"MU":1},key:value}]
        add("motion_material_tag_"+key+"_"+str(len(CASE_BOOK)),d,valid)
for flag in (0,1,False):
    d=dyn({"FORCE_INTEGRATION_REGION":{"MOTION_TYPE":0}})
    d["16_Material_Properties"]["16_1_3D_Element_Properties"]=[{"MAT_ID":1,"MagneticProperty":{"MU":1},"add_FORCE_for_DYNAMIC_MOTION":flag}]
    add("legacy_force_presence_"+str(len(CASE_BOOK)),d)

# One test per case keeps unittest reports reproducible and searchable.
class AdoptedInputTests(unittest.TestCase):
    pass
def make_test(case):
    def test(self):
        data=copy.deepcopy(case["data"]);before=copy.deepcopy(data)
        report=check_input(data)
        errors=[(d.code,d.path,d.message) for d in report.diagnostics if d.severity=="error"]
        self.assertEqual(not errors,case["valid"],str(errors))
        self.assertEqual(data,before)
        if case["exception"] and "mass_" in case["name"]:
            self.assertTrue(any(d.code=="MASS_TABLE_POLICY" for d in report.diagnostics))
    return test
for _case in CASE_BOOK:
    setattr(AdoptedInputTests,"test_"+_case["name"],make_test(_case))
if __name__=="__main__":unittest.main()
