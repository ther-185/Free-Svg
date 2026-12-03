"""Run the copy of the OCR tool provisioned for this user."""
import runpy

from local_runtime import enter_local_environment, runtime_directory


if __name__ == "__main__":
    enter_local_environment()
    runpy.run_path(str(runtime_directory() / "tools" / "ocr.py"), run_name="__main__")
