import pytest
from app.runtime.io_address import parse_absolute_io_address
from app.runtime.st_runtime import PLCProgramRuntime, compile_st

def test_parse_absolute_output():
    a=parse_absolute_io_address("%Q.0x21.7")
    assert (a.area,a.device_address,a.bit)==("Q",0x21,7)
    assert a.canonical=="%Q.0x21.7"

def test_reject_button_address_for_output_is_page_policy_not_parser():
    assert parse_absolute_io_address("%Q.0x20.0").device_address==0x20

def test_reject_bad_address():
    with pytest.raises(ValueError): parse_absolute_io_address("%Q.0x28.0")

def test_st_if_else_sets_absolute_output():
    source="""PROGRAM MAIN
VAR
 Enable : BOOL;
END_VAR
IF Enable THEN
 %Q.0x21.0 := TRUE;
ELSE
 %Q.0x21.0 := FALSE;
END_IF;
END_PROGRAM"""
    runtime=PLCProgramRuntime(); runtime.load(source); runtime.variables["Enable"]=True; runtime.running=True
    out=runtime.scan(lambda _a:False)
    assert out["%Q.0x21.0"] is True

def test_st_not_and_input_reference():
    source="""PROGRAM MAIN
IF NOT %I.0x22.1 THEN
 %Q.0x21.2 := TRUE;
ELSE
 %Q.0x21.2 := FALSE;
END_IF;
END_PROGRAM"""
    runtime=PLCProgramRuntime(); runtime.load(source); runtime.running=True
    out=runtime.scan(lambda a:False)
    assert out["%Q.0x21.2"] is True


def test_st_sensor_variable_comparison_drives_relay():
    source = """PROGRAM MAIN
VAR
 temp_1_temperature : REAL;
END_VAR
IF temp_1_temperature > 30.0 THEN
 %Q.0x21.0 := TRUE;
ELSE
 %Q.0x21.0 := FALSE;
END_IF;
END_PROGRAM"""
    runtime = PLCProgramRuntime(); runtime.load(source); runtime.variables["temp_1_temperature"] = 32.5; runtime.running = True
    assert runtime.scan(lambda _a: False)["%Q.0x21.0"] is True
