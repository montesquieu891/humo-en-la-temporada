"""Configuration and command line. No network, no key: FIRMS answers are simulated."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import requests
from pydantic import ValidationError

from humo_platform import cli
from humo_platform.config import Settings, get_settings, project_root
from humo_platform.ingestion.firms_client import FirmsApiError, FirmsClient

ROOT = Path(__file__).resolve().parents[1]
KEY = "0a1b2c3d" * 4
CSV = ("latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight,type\n"
       "-42.9,-71.6,340.0,0.4,0.4,{d},430,N,VIIRS,h,2,290.0,12.0,N,0\n-42.9,-71.6,341.0,0.4,0.4,{d},1830,N,VIIRS,h,2,291.0,15.0,D,0\n")


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """An empty project folder and no HUMO variable of the person who runs the tests."""
    before = dict(os.environ)
    for k in list(os.environ):
        if k.startswith("HUMO_") or k == "FIRMS_KEY":
            monkeypatch.delenv(k)
    monkeypatch.setenv("HUMO_HOME", str(tmp_path))
    yield tmp_path
    for k in set(os.environ) - set(before):  # get_settings loads .env files into the environment
        del os.environ[k]


def test_config_hash_of_existing_settings_does_not_change():
    assert Settings().config_hash() == "9a3147f0e46cdb28"
    assert Settings(bbox="-72,-43,-71,-42", firms_sources="VIIRS_SNPP_SP").config_hash() == "68e5acce2c5ab58c"


def test_paths_do_not_depend_on_the_current_folder(home, tmp_path_factory, monkeypatch):
    monkeypatch.chdir(home)
    assert Settings().database_url == "sqlite:///data/platform/humo_platform.db" and str(Settings().data_dir) == str(Path("data/platform"))
    monkeypatch.chdir(tmp_path_factory.mktemp("elsewhere"))
    s = Settings()
    assert s.data_dir == home / "data/platform"
    assert s.database_url == f"sqlite:///{(home / 'data/platform/humo_platform.db').as_posix()}"
    assert Settings(database_url="sqlite:///:memory:").database_url == "sqlite:///:memory:"
    assert Settings(database_url="postgresql+psycopg://u:p@h/d").database_url == "postgresql+psycopg://u:p@h/d"
    monkeypatch.delenv("HUMO_HOME")
    assert project_root() == ROOT


@pytest.mark.parametrize("bbox", ["", "1,2,3", "a,b,c,d", "-70.5,-43.4,-72.3,-39.4", "-72.3,-39.4,-70.5,-43.4", "nan,-43,-70,-39", "-72,-43,-70,95"])
def test_wrong_bbox_is_refused(bbox):
    with pytest.raises(ValidationError, match="bbox"):
        Settings(bbox=bbox)


@pytest.mark.parametrize("sources", ["", " , ", "VIIRS_SNPP_SP,VIIRS_SNP_SP"])
def test_wrong_sources_are_refused(sources):
    with pytest.raises(ValidationError, match="FIRMS source"):
        Settings(firms_sources=sources)


def test_repr_hides_credentials_and_a_missing_env_file_is_an_error():
    s = Settings(firms_key=KEY, database_url="postgresql+psycopg://u:hidden99@h/d")
    assert KEY not in repr(s) and "hidden99" not in repr(s)
    with pytest.raises(FileNotFoundError):
        get_settings("no/such.env")


def test_example_environment_file_gives_the_default_configuration(home):
    """It used to set engine version 1.0.0: whoever copied it stamped a false version on every event."""
    (home / ".env.platform").write_text((ROOT / ".env.platform.example").read_text(encoding="utf-8"), encoding="utf-8")
    s = get_settings()
    assert s.engine_version == Settings.model_fields["engine_version"].default and s.config_hash() == "9a3147f0e46cdb28"


@pytest.mark.parametrize("argv, message", [
    (["status"], "does not mean that there were no fires"),
    (["ingest", "--start", "2015-01-02", "--end", "2015-01-01"], "is after"),
    (["ingest", "--start", "2015-01-01", "--end", "2999-01-01"], "in the future"),
    (["ingest", "--start", "2015-01-01", "--end", "2015-01-02", "--bbox=-70,-43,-72,-42"], "west < east"),
    (["ingest", "--start", "2015-01-01", "--end", "2015-01-02", "--sources", "GOES"], "unknown FIRMS source: GOES"),
    (["ingest", "--start", "2015-01-01", "--end", "2015-01-02"], "FIRMS key is missing"),
    (["ingest", "--start", "2023-06-01", "--end", "2023-07-01"], "reserved for the independent audit"),
    (["ingest", "--start", "2010-01-01", "--end", "2026-06-01"], "reserved for the independent audit"),
    (["reconstruct-history", "--raw-glob", "data/raw/firms_crudo_sp*.csv"], "reserved for the independent audit"),
    (["reconstruct-history", "--raw-glob", "nothing_here/*.csv"], "No historical FIRMS CSVs"),
    (["attach-external-evidence", "--file", "nothing.json"], "file not found"),
    (["--env-file", "nothing.env", "status"], "environment file not found"),
])
def test_wrong_requests_exit_with_2(argv, message, capsys):
    assert cli.main(argv) == 2
    out, err = capsys.readouterr()
    assert message in err and out == "" and "Traceback" not in err


@pytest.mark.parametrize("argv", [["ingest", "--start", "yesterday", "--end", "2015-01-01"], ["reconstruct-history"],
                                  ["reconstruct-history", "--raw-glob", "x", "--export-version", "x/../../../escaped"], ["ingest", "--start", "2015-01-01", "--end", "2015-01-01", "--save-raw-subdir", "../.."]])
def test_wrong_arguments_exit_with_2(argv):
    with pytest.raises(SystemExit) as e:
        cli.main(argv)
    assert e.value.code == 2


def test_a_bad_setting_is_named_but_its_value_is_not_printed(monkeypatch, capsys):
    monkeypatch.setenv("HUMO_BBOX", "secret-looking-value")
    assert cli.main(["status"]) == 2
    err = capsys.readouterr().err
    assert "bbox" in err and "secret-looking-value" not in err


def _firms(monkeypatch, answer):
    monkeypatch.setenv("FIRMS_KEY", KEY)
    monkeypatch.setenv("HUMO_FIRMS_REQUEST_PAUSE_SEC", "0")
    monkeypatch.setattr(FirmsClient._fetch_window.retry, "sleep", lambda s: None)
    monkeypatch.setattr(requests.Session, "get", answer)


def test_ingest_status_and_explain(home, monkeypatch, capsys):
    class Answer:
        status_code = 200
        text = CSV.format(d="2015-02-20")
    _firms(monkeypatch, lambda self, url, timeout: Answer())
    argv = ["ingest", "--start", "2015-02-20", "--end", "2015-02-20", "--sources", "VIIRS_SNPP_SP"]
    assert cli.main(argv) == 0
    out, err = capsys.readouterr()
    assert json.loads(out)["records_inserted"] == 2 and KEY not in out + err
    assert cli.main(argv) == 0 and json.loads(capsys.readouterr().out)["records_inserted"] == 0
    assert cli.main(["status"]) == 0 and json.loads(capsys.readouterr().out)["detections_total"] == 2
    assert cli.main(["explain-event", "--event-id", "EVT-NONE"]) == 1
    assert (home / "data/platform/humo_platform.db").is_file()


@pytest.mark.parametrize("error", [requests.ConnectionError(f"cannot reach /api/area/csv/{KEY}/VIIRS"), FirmsApiError(f"Transient HTTP 503 {KEY}")])
def test_provider_failure_exits_with_3_and_is_not_an_absence(error, monkeypatch, capsys):
    def fail(self, url, timeout):
        raise error
    _firms(monkeypatch, fail)
    assert cli.main(["ingest", "--start", "2015-02-20", "--end", "2015-02-20", "--sources", "VIIRS_SNPP_SP"]) == 3
    err = capsys.readouterr().err
    assert KEY not in err
    *log, message = err.strip().splitlines()
    assert "not an absence of fires" in message and "Traceback" not in message
    assert all(json.loads(line)["level"] == "ERROR" for line in log)  # the detail goes in the structured log, never as raw text


def test_database_failure_exits_with_4_without_the_password(monkeypatch, capsys):
    monkeypatch.setenv("HUMO_DATABASE_URL", "postgresql+psycopg://humo:hidden99@127.0.0.1:9/humo?connect_timeout=2")
    assert cli.main(["status"]) == 4
    err = capsys.readouterr().err
    assert "hidden99" not in err and "Traceback" not in err


def test_module_runs_from_another_folder(home, tmp_path_factory):
    env = os.environ | {"PYTHONPATH": os.pathsep.join([str(ROOT), os.environ.get("PYTHONPATH", "")])}
    r = subprocess.run([sys.executable, "-m", "humo_platform.cli", "status"], cwd=tmp_path_factory.mktemp("elsewhere"), env=env, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2 and str(home) in r.stderr and not list(home.rglob("*.db"))


def test_a_log_record_that_cannot_be_written_does_not_print_the_key(monkeypatch, capsys):
    """By default `logging` answers a failed write with the raw record and its traceback on stderr."""
    from humo_platform.logging_utils import get_logger

    logger = get_logger("humo_platform.test_unwritable", secrets=[KEY])

    def broken(record):
        raise OSError("no space left")

    monkeypatch.setattr(logger.handlers[0].formatter, "format", broken)
    try:
        raise ValueError(f"cannot reach /api/area/csv/{KEY}/VIIRS")
    except ValueError:
        logger.error("failed with %s", KEY, exc_info=True)
    err = capsys.readouterr().err
    assert KEY not in err and "Traceback" not in err and "OSError" in err
