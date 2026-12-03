"""Punkt wejścia aplikacji: uruchamia główne okno ręcznej transkrypcji.

Poza oknem punkt wejścia obsługuje dwa przełączniki potrzebne przy odbiorze
wydania (faza 05): ``--version`` oraz ``--self-test``, który sprawdza
kompletność artefaktu bez otwierania interfejsu - także na maszynie bez
serwera okien.
"""

from __future__ import annotations

import argparse
import logging
import multiprocessing
import sys
from collections.abc import Sequence
from pathlib import Path

from transkryptor import __version__, diagnostics, fileio
from transkryptor.i18n import (
    ENGLISH,
    current_language,
    resolve_language,
    set_language,
    tr,
)

logger = logging.getLogger(__name__)

# Moduły, bez których artefakt jest niekompletny. Pakiet ASR jest wymagany
# nawet bez pobranego modelu: bez niego panel „Szkic ASR” zgłosiłby błąd
# dopiero w trakcie pracy użytkownika.
REQUIRED_MODULES = (
    "PySide6.QtWidgets",
    "PySide6.QtMultimedia",
    "PySide6.QtSvg",
    "docx",
    "faster_whisper",
    "ctranslate2",
    "onnxruntime",
    "sherpa_onnx",
    "av",
    "httpx",
    "huggingface_hub",
    "regex",
    "cryptography.hazmat.primitives.asymmetric.ed25519",
)


def _vad_asset() -> Path:
    """Ścieżka modelu wykrywania mowy dołączanego do faster-whisper."""
    import faster_whisper

    return Path(faster_whisper.__file__).parent / "assets" / "silero_vad_v6.onnx"


def self_test(stream=None) -> int:
    """Sprawdza, czy artefakt zawiera komplet środowiska uruchomieniowego.

    Zwraca 0, gdy wszystko jest na miejscu. Brak pobranego modelu ASR **nie**
    jest błędem: aplikacja ma się uruchamiać i pozwalać na pracę ręczną także
    bez niego (wymaganie wydania).
    """
    from importlib import import_module

    # Strumień rozstrzygany przy wywołaniu, a nie przy definicji: inaczej
    # funkcja pisałaby do wyjścia sprzed podmiany (także w testach).
    stream = stream if stream is not None else sys.stdout
    # Raport bywa po polsku, a wyjście - w kodowaniu bez polskich znaków
    # (Windows: przekierowanie do pliku lub potoku w cp1252). Znak spoza
    # kodowania nie może przerwać diagnostyki.
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(errors="replace")
    problems: list[str] = []
    print(f"Transkryptor {__version__}", file=stream)
    print(
        tr(
            "selftest.python",
            version=sys.version.split()[0],
            platform=sys.platform,
        ),
        file=stream,
    )
    print(
        (
            tr("selftest.mode.frozen")
            if getattr(sys, "frozen", False)
            else tr("selftest.mode.dev")
        ),
        file=stream,
    )

    for name in REQUIRED_MODULES:
        try:
            import_module(name)
        except Exception as error:  # noqa: BLE001 - raport, nie przerwanie
            problems.append(tr("selftest.missing_module", name=name, reason=error))
            print(f"  [{tr('selftest.error_tag')}] {name}", file=stream)
        else:
            print(f"  [ok]   {name}", file=stream)

    try:
        asset = _vad_asset()
    except Exception as error:  # noqa: BLE001
        problems.append(tr("selftest.asr_path", reason=error))
    else:
        if asset.is_file():
            print(f"  [ok]   {tr('selftest.vad')} ({asset.name})", file=stream)
        else:
            problems.append(tr("selftest.vad_missing", path=asset))
            print(f"  [{tr('selftest.error_tag')}] {tr('selftest.vad')}", file=stream)

    worker_problem = _check_asr_worker()
    if worker_problem is None:
        print(f"  [ok]   {tr('selftest.asr_worker')}", file=stream)
    else:
        problems.append(tr("selftest.asr_worker_failed", reason=worker_problem))
        print(
            f"  [{tr('selftest.error_tag')}] {tr('selftest.asr_worker')}", file=stream
        )

    from transkryptor.asr.manager import ModelManager

    manager = ModelManager()
    status = (
        tr("selftest.model.downloaded")
        if manager.is_downloaded()
        else tr("selftest.model.missing")
    )
    print(
        f"  [info] {tr('selftest.model', status=status, path=manager.model_dir)}",
        file=stream,
    )
    print(f"  [info] {tr('selftest.log', path=diagnostics.log_dir())}", file=stream)

    if problems:
        print("", file=stream)
        for problem in problems:
            print(f"{tr('selftest.error_tag')}: {problem}", file=stream)
        return 1
    print(f"\n{tr('selftest.complete')}", file=stream)
    return 0


def _check_asr_worker() -> str | None:
    """Start i odpowiedź procesu roboczego ASR; None = działa."""
    from transkryptor.asr.worker import AsrWorker

    worker = AsrWorker()
    try:
        if not worker.ping():
            return "timeout"
    except Exception as error:  # noqa: BLE001 - raport, nie przerwanie
        return str(error) or type(error).__name__
    finally:
        worker.shutdown()
    return None


def configure_language(qsettings=None) -> str:
    """Ustawia język tekstów z ustawień użytkownika (``system`` → język systemu).

    Wołane raz, przed zbudowaniem interfejsu: zmiana języka w ustawieniach
    działa od następnego uruchomienia.
    """
    from PySide6.QtCore import QLocale

    from transkryptor.ui.settings_store import SettingsStore

    setting = SettingsStore(qsettings).load().appearance.language
    return set_language(resolve_language(setting, QLocale.system().name()))


SCALE_FACTOR_ENV = "QT_SCALE_FACTOR"


def configure_ui_scale(qsettings=None, environ=None) -> float:
    """Skala interfejsu z ustawień (``Wygląd``) jako ``QT_SCALE_FACTOR``.

    Wołane przed utworzeniem ``QApplication`` - zmiana działa od następnego
    uruchomienia. Zmienna ustawiona ręcznie w systemie ma pierwszeństwo.
    Zwraca użytą skalę (1.0 - bez zmian).
    """
    import os

    from transkryptor.ui.settings_store import SettingsStore

    environ = os.environ if environ is None else environ
    if environ.get(SCALE_FACTOR_ENV):
        return 1.0
    scale = SettingsStore(qsettings).load().appearance.ui_scale_pct / 100
    if scale != 1.0:
        environ[SCALE_FACTOR_ENV] = f"{scale:g}"
    return scale


def install_qt_translations(app, language: str | None = None) -> bool:
    """Ładuje tłumaczenie Qt (przyciski Tak/Nie, Odrzuć/Anuluj…) dla języka UI.

    Język pochodzi z ustawień aplikacji (``configure_language``), a nie
    z systemu, żeby standardowe przyciski mówiły tym samym językiem co reszta
    interfejsu. Pliki ``qtbase_*.qm`` dostarcza PySide6 (także w artefakcie
    wydania). Angielski to język źródłowy Qt - nie wymaga pliku. Zwraca
    False, gdy tłumaczenia nie znaleziono - wtedy przyciski są angielskie.
    """
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    language = language or current_language()
    if language == ENGLISH:
        return True
    translator = QTranslator(app)
    loaded = translator.load(
        QLocale(language),
        "qtbase",
        "_",
        QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath),
    )
    if loaded:
        app.installTranslator(translator)
    return loaded


class _HelpFormatter(argparse.HelpFormatter):
    """Nagłówek „usage:” w języku interfejsu (argparse ma go po angielsku)."""

    def add_usage(self, usage, actions, groups, prefix=None):  # API argparse
        super().add_usage(usage, actions, groups, prefix or f"{tr('cli.usage')} ")


def build_parser() -> argparse.ArgumentParser:
    """Argumenty wiersza poleceń z pomocą w języku interfejsu."""
    parser = argparse.ArgumentParser(
        prog="transkryptor",
        description=tr("cli.description"),
        formatter_class=_HelpFormatter,
        add_help=False,
    )
    options = parser.add_argument_group(tr("cli.options"))
    options.add_argument("-h", "--help", action="help", help=tr("cli.help"))
    options.add_argument(
        "--version",
        action="version",
        version=f"Transkryptor {__version__}",
        help=tr("cli.version"),
    )
    options.add_argument("--self-test", action="store_true", help=tr("cli.self_test"))
    files = parser.add_argument_group(tr("cli.arguments"))
    files.add_argument("paths", nargs="*", metavar=tr("cli.file"), help=tr("cli.files"))
    return parser


def main(argv: list[str] | None = None) -> int:
    # Proces roboczy ASR (``asr/worker.py``) w wydaniu PyInstaller startuje
    # z tego samego pliku wykonywalnego - freeze_support go obsługuje i kończy.
    multiprocessing.freeze_support()
    # Odczyt umask zmienia ją na chwilę - poza Linuksem robimy to raz, zanim
    # powstaną wątki (fileio.process_umask).
    fileio.remember_umask()
    configure_language()
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)

    if args.self_test:
        return self_test()

    start_diagnostics()
    configure_ui_scale()
    from transkryptor.ui import qt_messages
    from transkryptor.ui.application import Application
    from transkryptor.ui.theme import apply_theme

    # Komunikaty Qt (także z tworzenia aplikacji) trafiają do dziennika.
    qt_messages.install()

    app = Application(sys.argv[:1])
    app.setApplicationName("transkryptor")
    app.setApplicationDisplayName("Transkryptor")
    app.setApplicationVersion(__version__)
    # Nazwa pliku .desktop - portal pulpitu (Wayland, Flatpak) rozpoznaje aplikację.
    app.setDesktopFileName(app.applicationName())
    install_qt_translations(app)
    apply_theme(app)
    log_qt_environment(app)
    # Odwołanie trzyma okno przy życiu do końca pętli zdarzeń.
    window = open_main_window(app, [Path(path) for path in args.paths])
    code = app.exec()
    del window
    logger.info("Session ended (exit code %d)", code)
    return code


def open_main_window(app, paths: Sequence[Path] = ()):
    """Ekran startowy ze sprawdzaniem aktualizacji, potem okno główne.

    Okno powstaje, gdy ekran sprawdza aktualizacje. Po zakończeniu albo
    „Pomiń” sprawdzenie przejmuje kontroler aktualizacji okna, który
    proponuje pobranie nowej wersji - pobiera ją dopiero na polecenie.
    """
    from transkryptor.ui.launch_file import open_launch_file
    from transkryptor.ui.main_window import MainWindow
    from transkryptor.ui.startup_screen import StartupScreen
    from transkryptor.ui.update_controller import UpdateThread
    from transkryptor.update.service import UpdateService

    screen = StartupScreen()
    thread = UpdateThread.checking(UpdateService())
    screen.attach(thread)
    screen.skipped.connect(lambda: logger.info("Startup update check skipped"))
    screen.show()
    app.processEvents()
    thread.start()
    window = MainWindow()
    screen.wait()
    # Komunikaty startowe po kolei, gdy okno już widać (ui/notice_queue.py):
    # najpierw odzyskanie pracy po awarii (ACC-30) i błędne reguły, potem
    # ostrzeżenie o luce z wyniku sprawdzenia, na końcu samouczek.
    window.notices.post(window.session.offer_recovery)
    window.notices.post(window.preferences.report_rule_errors)
    if paths:
        # Jeden plik naraz - okno ma jedną transkrypcję (pozostałe pomija).
        window.notices.post(lambda: open_launch_file(window, paths[0]))
    window.updates.adopt(thread)
    window.notices.post(window.tutorials.start_first_run)
    window.show()
    screen.deleteLater()
    return window


def start_diagnostics() -> None:
    """Dziennik błędów okna: plik, zapis awarii i nagłówek sesji.

    Awaria natywna z poprzedniego uruchomienia (``crash.log``) trafia do
    dziennika zaraz za nagłówkiem nowej sesji.
    """
    if diagnostics.configure_logging() is None:
        return
    diagnostics.enable_crash_log()
    diagnostics.log_session_start([("ui_language", current_language())])
    diagnostics.collect_crash_report()


def log_qt_environment(app) -> None:
    """Qt, wtyczka platformy i ekrany - częste źródło błędów wyświetlania."""
    from PySide6.QtCore import QLocale, qVersion

    screens = ", ".join(
        f"{screen.size().width()}x{screen.size().height()}"
        f"@{screen.devicePixelRatio():g}"
        for screen in app.screens()
    )
    logger.info(
        "Qt %s, platform %s, locale %s, screens: %s",
        qVersion(),
        app.platformName(),
        QLocale.system().name(),
        screens or "none",
    )


if __name__ == "__main__":
    raise SystemExit(main())
