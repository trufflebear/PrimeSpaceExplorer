from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_app_displays_foundation_page():
    app_path = Path(__file__).resolve().parents[1] / "src" / "primespace" / "app.py"
    app = AppTest.from_file(str(app_path)).run()

    assert not app.exception
    assert app.title[0].value == "PrimeSpaceExplorer"
    assert "Integer Landscape" in app.caption[0].value
    assert any(item.value.startswith("Integers ") for item in app.subheader)
    number_inputs = {widget.label: widget.value for widget in app.number_input}
    assert number_inputs["Starting integer"] == 1
    assert number_inputs["Ending integer"] == 1000
    assert number_inputs["Columns"] == 40
    assert any(item.label == "Compare grid geometries" for item in app.checkbox)
