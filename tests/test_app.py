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


def test_jump_button_updates_viewport_before_widgets_are_created():
    app_path = Path(__file__).resolve().parents[1] / "src" / "primespace" / "app.py"
    app = AppTest.from_file(str(app_path)).run()

    app.number_input(key="jump-target").set_value(20).run()
    next(button for button in app.button if button.label == "Jump").click().run()

    assert not app.exception
    number_inputs = {widget.label: widget.value for widget in app.number_input}
    assert number_inputs["Starting integer"] == 20
    assert number_inputs["Ending integer"] == 1019


def test_column_and_page_controls_update_widget_state_safely():
    app_path = Path(__file__).resolve().parents[1] / "src" / "primespace" / "app.py"
    app = AppTest.from_file(str(app_path)).run()

    app.button(key="more-columns").click().run()
    assert not app.exception
    assert app.number_input(key="viewport_columns").value == 41

    app.button(key="fewer-columns").click().run()
    assert not app.exception
    assert app.number_input(key="viewport_columns").value == 40

    app.number_input(key="viewport_start").set_value(100).run()
    app.number_input(key="viewport_end").set_value(200).run()
    next(button for button in app.button if button.label == "Next →").click().run()

    assert not app.exception
    number_inputs = {widget.label: widget.value for widget in app.number_input}
    assert number_inputs["Starting integer"] == 201
    assert number_inputs["Ending integer"] == 301

    next(button for button in app.button if button.label == "← Previous").click().run()

    assert not app.exception
    number_inputs = {widget.label: widget.value for widget in app.number_input}
    assert number_inputs["Starting integer"] == 100
    assert number_inputs["Ending integer"] == 200
