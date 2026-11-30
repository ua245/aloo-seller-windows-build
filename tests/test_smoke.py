import os
import subprocess
import sys


def test_cli_smoke_creates_store_and_calculates_profit(tmp_path):
    env = {**os.environ, "PYTHONPATH": "src", "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run([sys.executable, "-m", "aloo_seller", "--smoke", str(tmp_path)],
                            cwd=os.getcwd(), env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "aloo-seller.db").exists()
    assert "profit=700" in result.stdout


def test_packaging_entrypoint_runs_smoke(tmp_path):
    env = {**os.environ, "PYTHONPATH": "src", "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run([sys.executable, "src/aloo_seller/launcher.py", "--smoke", str(tmp_path)],
                            cwd=os.getcwd(), env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_gui_smoke_initializes_main_window(tmp_path):
    env = {**os.environ, "PYTHONPATH": "src", "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run([sys.executable, "-m", "aloo_seller", "--gui-smoke", str(tmp_path)],
                            cwd=os.getcwd(), env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "aloo-seller.db").exists()
