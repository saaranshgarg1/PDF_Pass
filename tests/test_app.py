"""End-to-end verification tests for PDF Pass v2.0 core & UI."""

from __future__ import annotations

import os
import tempfile
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pikepdf
from PySide6.QtWidgets import QApplication

import core.config as cfg
from core.history import HistoryStore
from core.naming import preview_plan, resolve_output_path
from core.password_gen import (
    clean_password_text,
    expand_numeric_pattern,
    generate_case_variants,
    generate_dates,
    generate_pins,
)
from core.pdf_engine import (
    check_pdf_status,
    encrypt_pdf,
    inspect_pdf,
    save_unlocked_detail,
    undo_unlock,
)
from ui.main_window import MainWindow
from ui.styles import apply_app_theme


def _make_sample_pdf(path: Path, user_pwd: str = "", owner_pwd: str = "") -> Path:
    pdf = pikepdf.new()
    pdf.add_blank_page(page_size=(200, 200))
    pdf.add_blank_page(page_size=(200, 200))
    if user_pwd or owner_pwd:
        enc = pikepdf.Encryption(user=user_pwd, owner=owner_pwd or user_pwd, R=6)
        pdf.save(str(path), encryption=enc)
    else:
        pdf.save(str(path))
    pdf.close()
    return path


def test_output_locations_and_renaming() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        fixed_dir = root / "fixed_out"

        # 1. Default behavior: same_dir + source -> {name}_back.pdf, result -> {name}.pdf
        src1 = _make_sample_pdf(root / "invoice.pdf", user_pwd="secret123")
        s_default = {
            "mode": "same_dir",
            "output_template": "{name}.pdf",
            "backup_template": "{name}_back.pdf",
            "original_action": "rename",
            "conflict_policy": "auto_number",
            "verify_output": True,
        }
        res1 = save_unlocked_detail(str(src1), "secret123", s_default)
        assert Path(res1.output_path) == root / "invoice.pdf"
        assert Path(res1.backup_path) == root / "invoice_back.pdf"
        assert (root / "invoice.pdf").exists()
        assert (root / "invoice_back.pdf").exists()
        assert check_pdf_status(str(root / "invoice.pdf"))[0] == "open"
        assert check_pdf_status(str(root / "invoice_back.pdf"))[0] == "locked"

        # Undo restores original locked file and removes unlocked output
        ok, _ = undo_unlock(res1.output_path, res1.backup_path, str(src1))
        assert ok
        assert check_pdf_status(str(src1))[0] == "locked"
        assert not (root / "invoice_back.pdf").exists()

        # 2. Fixed directory + custom templates
        s_fixed = {
            "mode": "absolute",
            "abs_dir": str(fixed_dir),
            "output_template": "clean_{name}_{index}.pdf",
            "backup_template": "{name}_orig.pdf",
            "original_action": "rename",
            "conflict_policy": "auto_number",
            "verify_output": True,
        }
        res2 = save_unlocked_detail(str(src1), "secret123", s_fixed, index=3)
        assert Path(res2.output_path) == fixed_dir / "clean_invoice_003.pdf"
        assert Path(res2.backup_path) == root / "invoice_orig.pdf"
        assert Path(res2.output_path).exists()
        assert Path(res2.backup_path).exists()

        # 3. Configurable path template ({dir}/{parent}/out)
        src3 = _make_sample_pdf(root / "bank.pdf", user_pwd="dob1995")
        s_tpl = {
            "mode": "template",
            "dir_template": "{dir}/unlocked_{year}",
            "output_template": "{name}_open.pdf",
            "original_action": "keep",
            "conflict_policy": "auto_number",
            "verify_output": True,
        }
        expected_out = resolve_output_path(str(src3), s_tpl)
        res3 = save_unlocked_detail(str(src3), "dob1995", s_tpl)
        assert res3.output_path == expected_out
        assert Path(res3.output_path).exists()
        assert src3.exists()

        # 4. Ask mode with override_dir
        ask_dir = root / "chosen_dir"
        s_ask = dict(s_tpl, mode="ask", output_template="{name}.pdf")
        res4 = save_unlocked_detail(str(src3), "dob1995", s_ask, override_dir=str(ask_dir))
        assert Path(res4.output_path) == ask_dir / "bank.pdf"
        assert Path(res4.output_path).exists()

        # 5. Literal extension handling: {name}.bak must NOT become report.bak.pdf
        src4 = _make_sample_pdf(root / "report.pdf", user_pwd="pw")
        s_bak = {
            "mode": "same_dir",
            "output_template": "{name}.pdf",
            "backup_template": "{name}.bak",
            "original_action": "rename",
            "conflict_policy": "auto_number",
            "verify_output": True,
        }
        res5 = save_unlocked_detail(str(src4), "pw", s_bak)
        assert Path(res5.backup_path) == root / "report.bak"
        assert (root / "report.bak").exists()
        assert not (root / "report.bak.pdf").exists()
        assert Path(res5.output_path) == root / "report.pdf"

        # 6. Preview plan sanity
        plan = preview_plan(str(src3), s_default)
        assert plan.output_name == "bank.pdf"
        assert plan.backup_name == "bank_back.pdf"
        plan_bak = preview_plan(str(src3), s_bak)
        assert plan_bak.backup_name == "bank.bak"


def test_hot_watcher_no_timestamp_filter() -> None:
    from PySide6.QtCore import QEventLoop, QTimer
    from core.hot_watcher import HotWatcher

    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        old_pdf = _make_sample_pdf(root / "old_2015.pdf", user_pwd="pw")
        # Set file timestamp to 2015-01-01 to prove timestamps are never checked
        os.utime(old_pdf, (1420070400, 1420070400))

        detected: list[str] = []
        watcher = HotWatcher()
        watcher.new_pdf_detected.connect(detected.append)
        watcher.start(str(root))

        loop = QEventLoop()
        QTimer.singleShot(1600, loop.quit)
        loop.exec()
        watcher.stop()

        assert len(detected) == 1
        assert Path(detected[0]).name == "old_2015.pdf"


def test_inspector_encrypt_and_owner_restrictions() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        plain = _make_sample_pdf(root / "plain.pdf")
        enc_path = root / "protected.pdf"
        encrypt_pdf(
            str(plain),
            str(enc_path),
            "userpw",
            owner_password="ownerpw",
            aes_256=True,
            allow_print=True,
            allow_copy=False,
        )
        info_locked = inspect_pdf(str(enc_path))
        assert info_locked.needs_user_password
        assert info_locked.encryption_label == "AES-256"

        info_open = inspect_pdf(str(enc_path), password="userpw")
        assert info_open.page_count == 2
        assert info_open.permissions["Print (High-Res)"] is True
        assert info_open.permissions["Copy / Extract"] is False

        # Owner-only restricted PDF
        owner_only = _make_sample_pdf(root / "restricted.pdf", user_pwd="", owner_pwd="admin")
        kind, _enc, _err = check_pdf_status(str(owner_only))
        assert kind == "owner_restricted"


def test_password_generators_and_history() -> None:
    pins = generate_pins(1, 5, width=4, prefix="P")
    assert pins == ["P0001", "P0002", "P0003", "P0004", "P0005"]

    dates = generate_dates(date(2000, 1, 1), date(2000, 1, 3), fmt_key="DDMMYYYY")
    assert dates == ["01012000", "02012000", "03012000"]

    pat = expand_numeric_pattern("AB{01-02}{8-9}")
    assert pat == ["AB018", "AB019", "AB028", "AB029"]

    cleaned, orig, final = clean_password_text("b\na\nb\n\na", dedupe=True, sort_mode="alpha")
    assert (cleaned, orig, final) == ("a\nb", 4, 2)

    assert "Abc" in generate_case_variants(["abc"])

    with tempfile.TemporaryDirectory() as tmp:
        h = HistoryStore(Path(tmp) / "hist.json")
        h.add(source_path="a.pdf", output_path="a.pdf", backup_path="a_back.pdf", status="unlocked", password="pw")
        assert h.stats()["unlocked"] == 1
        csv_p = Path(tmp) / "h.csv"
        json_p = Path(tmp) / "h.json"
        h.export_csv(str(csv_p), include_passwords=False)
        h.export_json(str(json_p), include_passwords=False)
        assert "pw" not in csv_p.read_text(encoding="utf-8")
        assert "[REDACTED]" in json_p.read_text(encoding="utf-8")


def test_ui_smoke() -> None:
    app = QApplication.instance() or QApplication([])
    apply_app_theme(app, "dark")
    win = MainWindow()
    for i in range(6):
        win.switch_tab(i)
    apply_app_theme(app, "light", [win])
    win.close()


if __name__ == "__main__":
    test_output_locations_and_renaming()
    test_hot_watcher_no_timestamp_filter()
    test_inspector_encrypt_and_owner_restrictions()
    test_password_generators_and_history()
    test_ui_smoke()
    print("ALL TESTS PASSED")
