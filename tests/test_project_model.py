from app.plc.project_model import PLCProject, POU, LDNetwork

def test_pou_project_roundtrip(tmp_path):
    project = PLCProject()
    project.add_pou(POU("MAIN", "PROGRAM", "ST", "PROGRAM MAIN\nEND_PROGRAM"))
    project.add_pou(POU("FB_Sequence", "FUNCTION_BLOCK", "ST", ""))
    path = tmp_path / "project.json"
    project.save(path)
    loaded = PLCProject.load(path)
    assert loaded.pous["MAIN"].pou_type == "PROGRAM"
    assert loaded.pous["FB_Sequence"].pou_type == "FUNCTION_BLOCK"

def test_ld_series_contacts_to_st():
    rung = LDNetwork("Rung1", [{"symbol":"Start_Button", "kind":"NO"}, {"symbol":"Stop_OK", "kind":"NC"}], "Motor_Run")
    assert rung.to_st() == "Motor_Run := Start_Button AND NOT Stop_OK;"
