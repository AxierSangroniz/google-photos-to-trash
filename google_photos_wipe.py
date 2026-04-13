#!/usr/bin/env python3
"""
Move all Google Photos items to trash using web automation.

This script intentionally DOES NOT empty the trash.
"""

from __future__ import annotations

import argparse
import getpass
import re
from pathlib import Path
from typing import Iterable, Sequence

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


HOME_URL = "https://photos.google.com/"

MOVE_TO_TRASH_PATTERNS: Sequence[str] = (
    r"move to trash",
    r"mover a la papelera",
    r"mover a papelera",
    r"send to trash",
    r"enviar a la papelera",
    r"delete",
    r"eliminar",
    r"trash",
    r"papelera",
)
CONFIRM_MOVE_PATTERNS: Sequence[str] = (
    r"move to trash",
    r"mover a la papelera",
    r"delete",
    r"eliminar",
    r"ok",
    r"aceptar",
)
DAY_GROUP_CHECKBOX_PATTERNS: Sequence[str] = (
    r"select photos from",
    r"select all photos from",
    r"seleccionar fotos de",
    r"seleccionar todas las fotos de",
)
DAY_HEADER_TEXT_PATTERNS: Sequence[str] = (
    r"^(lun|mar|mie|jue|vie|sab|dom)[,\\.]?\\s",
    r"^(mon|tue|wed|thu|fri|sat|sun)[,\\.]?\\s",
    r"^(hoy|ayer|today|yesterday)$",
)
PASSWORD_STEP_PATTERNS: Sequence[str] = (
    r"use your password",
    r"enter your password",
    r"usar tu contrase",
    r"introduce tu contrase",
    r"try another way",
    r"probar de otra forma",
    r"probar otra forma",
    r"choose another option",
    r"elegir otra opci",
)
LOGIN_BUTTON_PATTERNS: Sequence[str] = (
    r"sign in",
    r"iniciar sesi[oó]n",
    r"acceder",
)
LIBRARY_EMPTY_PATTERNS: Sequence[str] = (
    r"no photos",
    r"no hay fotos",
    r"there are no photos",
    r"your photos and videos will appear here",
    r"tus fotos y videos apareceran aqui",
    r"back up your photos",
    r"hacer copia de seguridad",
)


def _click_first_match(
    page,
    patterns: Iterable[str],
    timeout_ms: int = 1200,
    roles: Sequence[str] = ("button", "menuitem", "link", "checkbox"),
) -> str | None:
    for pattern in patterns:
        regex = re.compile(pattern, re.IGNORECASE)
        for role in roles:
            try:
                page.get_by_role(role, name=regex).first.click(timeout=timeout_ms)
                return f"{role}:{pattern}"
            except Exception:
                pass

    for pattern in patterns:
        try:
            page.locator(f"text=/{pattern}/i").first.click(timeout=timeout_ms)
            return f"text:{pattern}"
        except Exception:
            pass

    return None


def _matches_action(page, patterns: Iterable[str], timeout_ms: int = 900) -> bool:
    for pattern in patterns:
        regex = re.compile(pattern, re.IGNORECASE)
        for role in ("button", "menuitem", "link"):
            try:
                if page.get_by_role(role, name=regex).first.is_visible(timeout=timeout_ms):
                    return True
            except Exception:
                pass
    return False


def _page_contains_text(page, patterns: Iterable[str], timeout_ms: int = 900) -> bool:
    for pattern in patterns:
        try:
            if page.locator(f"text=/{pattern}/i").first.is_visible(timeout=timeout_ms):
                return True
        except Exception:
            pass
    return False


def _is_library_empty(page) -> bool:
    return _page_contains_text(page, LIBRARY_EMPTY_PATTERNS, timeout_ms=900)


def _is_login_page(page) -> bool:
    url = page.url.lower()
    if "accounts.google.com" in url or "/signin/" in url:
        return True

    for selector in ("input[type='email']", "input[name='identifier']", "input[type='password']"):
        try:
            if page.locator(selector).first.is_visible(timeout=400):
                return True
        except Exception:
            pass

    for pattern in LOGIN_BUTTON_PATTERNS:
        regex = re.compile(pattern, re.IGNORECASE)
        for role in ("button", "link"):
            try:
                if page.get_by_role(role, name=regex).first.is_visible(timeout=400):
                    return True
            except Exception:
                pass
    return False


def _fill_first_visible(page, selectors: Sequence[str], value: str, timeout_ms: int = 2000) -> bool:
    for selector in selectors:
        try:
            field = page.locator(selector).first
            field.wait_for(state="visible", timeout=timeout_ms)
            field.fill(value, timeout=timeout_ms)
            return True
        except Exception:
            pass
    return False


def _hover_day_header_anchor(page) -> bool:
    for pattern in DAY_HEADER_TEXT_PATTERNS:
        locator = page.locator(f"text=/{pattern}/i")
        try:
            count = min(locator.count(), 10)
        except Exception:
            count = 0
        for idx in range(count):
            try:
                item = locator.nth(idx)
                if not item.is_visible(timeout=400):
                    continue
                box = item.bounding_box()
                if not box:
                    continue
                hover_x = box["x"] + min(box["width"] * 0.2, 30)
                hover_y = box["y"] + min(box["height"] / 2, 16)
                if hover_x < 8 or hover_y < 70:
                    continue
                page.mouse.move(hover_x, hover_y)
                page.wait_for_timeout(180)
                return True
            except Exception:
                pass
    return False


def _select_day_group(page) -> bool:
    for attempt in range(3):
        for pattern in DAY_GROUP_CHECKBOX_PATTERNS:
            locator = page.get_by_role("checkbox", name=re.compile(pattern, re.IGNORECASE))
            try:
                count = min(locator.count(), 30)
            except Exception:
                count = 0

            for idx in range(count):
                try:
                    item = locator.nth(idx)
                    if not item.is_visible(timeout=350):
                        continue
                    checked = (item.get_attribute("aria-checked") or "").strip().lower()
                    if checked == "true":
                        continue
                    item.click(timeout=900)
                    page.wait_for_timeout(250)
                    if _matches_action(page, MOVE_TO_TRASH_PATTERNS, timeout_ms=900):
                        print(f"Seleccion por dia detectada: checkbox:{pattern}")
                        return True
                except Exception:
                    pass

        if attempt == 0:
            _hover_day_header_anchor(page)
        else:
            page.mouse.wheel(0, 900)
            _hover_day_header_anchor(page)
        page.wait_for_timeout(220)

    # Fallback: use any visible unchecked checkbox.
    generic = page.get_by_role("checkbox")
    try:
        generic_count = min(generic.count(), 30)
    except Exception:
        generic_count = 0

    for idx in range(generic_count):
        try:
            item = generic.nth(idx)
            if not item.is_visible(timeout=300):
                continue
            checked = (item.get_attribute("aria-checked") or "").strip().lower()
            if checked == "true":
                continue
            item.click(timeout=900)
            page.wait_for_timeout(250)
            if _matches_action(page, MOVE_TO_TRASH_PATTERNS, timeout_ms=900):
                print("Seleccion detectada: checkbox generico")
                return True
        except Exception:
            pass

    # If a photo detail page opened by mistake, return to grid.
    if "/photo/" in page.url.lower():
        try:
            page.keyboard.press("Escape")
            page.wait_for_timeout(250)
        except Exception:
            pass

    return False


def _move_current_selection_to_trash(page) -> bool:
    clicked = _click_first_match(page, MOVE_TO_TRASH_PATTERNS, timeout_ms=1200)
    if not clicked:
        return False
    print(f"Accion detectada: {clicked}")

    page.wait_for_timeout(350)
    confirm = _click_first_match(page, CONFIRM_MOVE_PATTERNS, timeout_ms=1200)
    if not confirm:
        return False
    print(f"Confirmacion detectada: {confirm}")
    return True


def _prompt_credentials(
    email_arg: str | None,
    password_arg: str | None,
    visible_password_prompt: bool,
) -> tuple[str, str]:
    email = (email_arg or "").strip()
    while not email:
        email = input("Usuario de Google (correo): ").strip()

    if password_arg:
        password = password_arg
    else:
        password = ""
        while not password:
            if visible_password_prompt:
                password = input("Contrasena de Google (visible): ")
            else:
                print("Contrasena oculta: aunque no veas caracteres, se estan escribiendo.")
                try:
                    password = getpass.getpass("Contrasena de Google (oculta): ")
                except Exception:
                    password = ""
                if not password:
                    print("No se pudo capturar la contrasena en modo oculto.")
                    print("Prueba con --visible-password-prompt.")

    return email, password


def _prompt_retry_or_exit() -> bool:
    while True:
        choice = input("Elige: [R] Reintentar lote / [F] Finalizar y salir: ").strip().lower()
        if choice in ("r", "reintentar", "retry"):
            return True
        if choice in ("", "f", "finalizar", "fin", "salir", "exit", "q"):
            return False
        print("Opcion no valida. Escribe R o F.")


def _login_google(page, email: str, password: str, timeout_ms: int) -> bool:
    page.goto(HOME_URL, wait_until="domcontentloaded", timeout=timeout_ms)
    page.wait_for_timeout(900)
    if not _is_login_page(page):
        return True

    print("Intentando iniciar sesion automaticamente...")
    email_ok = _fill_first_visible(
        page,
        selectors=("input[type='email']", "input[name='identifier']"),
        value=email,
        timeout_ms=min(timeout_ms, 20000),
    )
    if not email_ok:
        return False
    page.keyboard.press("Enter")
    page.wait_for_timeout(1400)

    password_ready = False
    for _ in range(16):
        if _fill_first_visible(
            page,
            selectors=("input[type='password']", "input[name='Passwd']"),
            value="",
            timeout_ms=700,
        ):
            password_ready = True
            break
        _click_first_match(
            page,
            patterns=PASSWORD_STEP_PATTERNS,
            timeout_ms=700,
            roles=("button", "link", "menuitem"),
        )
        page.wait_for_timeout(700)

    if not password_ready:
        return False

    password_ok = _fill_first_visible(
        page,
        selectors=("input[type='password']", "input[name='Passwd']"),
        value=password,
        timeout_ms=min(timeout_ms, 20000),
    )
    if not password_ok:
        return False
    page.keyboard.press("Enter")

    for _ in range(25):
        page.wait_for_timeout(900)
        if "challenge" in page.url.lower():
            return False
        if "photos.google.com" in page.url.lower() and not _is_login_page(page):
            print("Sesion iniciada.")
            return True
    return False


def move_all_photos_to_trash(
    profile_dir: Path,
    headless: bool,
    auto_yes: bool,
    timeout_ms: int,
    max_batches: int,
    email: str,
    password: str,
) -> None:
    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            channel="chrome",
            headless=headless,
            viewport={"width": 1440, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"],
        )

        try:
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
            page = context.pages[0] if context.pages else context.new_page()

            if not auto_yes:
                typed = input('Escribe "BORRAR TODO" para continuar: ').strip()
                if typed != "BORRAR TODO":
                    raise SystemExit("Operacion cancelada.")

            if not _login_google(page, email=email, password=password, timeout_ms=timeout_ms):
                if headless:
                    raise SystemExit(
                        "No pude completar login automatico en modo --headless. "
                        "Ejecuta sin --headless para completar login/2FA manualmente."
                    )
                print(
                    "No pude completar login automatico. "
                    "Completa login/2FA manualmente en el navegador abierto."
                )
                input("Pulsa Enter cuando ya estes dentro de Google Photos...")
                page.goto(HOME_URL, wait_until="domcontentloaded", timeout=timeout_ms)
                page.wait_for_timeout(1000)
                if _is_login_page(page):
                    raise SystemExit("No hay sesion activa. Cancelando.")

            batches_deleted = 0
            user_stopped = False
            for batch_idx in range(1, max_batches + 1):
                page.goto(HOME_URL, wait_until="domcontentloaded", timeout=timeout_ms)
                page.wait_for_timeout(900)

                if _is_login_page(page):
                    if not _login_google(page, email=email, password=password, timeout_ms=timeout_ms):
                        raise SystemExit("Sesion cerrada y no pude reautenticar.")
                    page.goto(HOME_URL, wait_until="domcontentloaded", timeout=timeout_ms)
                    page.wait_for_timeout(900)

                if _is_library_empty(page):
                    print("No se detectan mas fotos en la biblioteca.")
                    break

                selected = False
                for _ in range(8):
                    if _select_day_group(page):
                        selected = True
                        break
                    page.mouse.wheel(0, 1400)
                    page.wait_for_timeout(250)

                if not selected:
                    if batches_deleted == 0 and not _is_library_empty(page):
                        if _is_login_page(page):
                            raise SystemExit("No hay sesion activa en Google Photos.")
                        if headless:
                            raise SystemExit(
                                "No pude seleccionar ningun grupo en modo --headless. "
                                "Ejecuta sin --headless para validar login/challenges y vista de biblioteca."
                            )
                        print(
                            "No pude detectar grupos de fotos. "
                            "Verifica que ya estas en la vista principal de Google Photos."
                        )
                        if not _prompt_retry_or_exit():
                            print("Proceso finalizado por el usuario.")
                            user_stopped = True
                            break
                        page.goto(HOME_URL, wait_until="domcontentloaded", timeout=timeout_ms)
                        page.wait_for_timeout(900)
                        if _select_day_group(page):
                            selected = True
                        else:
                            if not _prompt_retry_or_exit():
                                print("Proceso finalizado por el usuario.")
                                user_stopped = True
                                break
                            raise SystemExit(
                                "No pude seleccionar ningun lote. "
                                "Revisa login/2FA o cambios de interfaz de Google Photos."
                            )
                    else:
                        print("No pude seleccionar mas grupos de fotos automaticamente.")
                        break

                if not _move_current_selection_to_trash(page):
                    print("No pude mover el lote actual a la papelera. Fin de ejecucion.")
                    break

                batches_deleted += 1
                print(f"Lote completado: {batch_idx}")
                page.wait_for_timeout(700)
            else:
                print("Se alcanzo el maximo de lotes configurado.")

            if user_stopped:
                print(f"Total de lotes movidos a papelera: {batches_deleted}")
                print("Proceso finalizado por el usuario.")
                return

            if batches_deleted == 0 and not _is_library_empty(page):
                raise SystemExit(
                    "No se movio ningun lote y la biblioteca no parece vacia. "
                    "La sesion o la deteccion de UI no es valida en este entorno."
                )

            print(f"Total de lotes movidos a papelera: {batches_deleted}")
            print("Proceso completado: solo se movieron fotos a la papelera.")

        except PlaywrightTimeoutError as exc:
            raise SystemExit(f"Timeout en automatizacion: {exc}") from exc
        finally:
            context.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mueve fotos de Google Photos a la papelera (sin vaciarla)."
    )
    parser.add_argument(
        "--profile-dir",
        default=".playwright-google-profile",
        help="Directorio del perfil de navegador persistente (default: .playwright-google-profile).",
    )
    parser.add_argument(
        "--email",
        default=None,
        help="Correo de Google (si no se pasa, se solicita por consola).",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Contrasena de Google (si no se pasa, se solicita por consola).",
    )
    parser.add_argument(
        "--max-batches",
        type=int,
        default=500,
        help="Numero maximo de lotes por ejecucion (default: 500).",
    )
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=90000,
        help="Timeout en milisegundos por navegacion/espera (default: 90000).",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help='Omite la confirmacion manual de "BORRAR TODO".',
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Ejecuta sin ventana grafica (no recomendado para login/2FA).",
    )
    parser.add_argument(
        "--visible-password-prompt",
        action="store_true",
        help="Pide la contrasena en modo visible (por defecto se pide oculta).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    profile_dir = Path(args.profile_dir).resolve()
    profile_dir.mkdir(parents=True, exist_ok=True)

    email, password = _prompt_credentials(
        args.email,
        args.password,
        args.visible_password_prompt,
    )
    move_all_photos_to_trash(
        profile_dir=profile_dir,
        headless=args.headless,
        auto_yes=args.yes,
        timeout_ms=args.timeout_ms,
        max_batches=args.max_batches,
        email=email,
        password=password,
    )


if __name__ == "__main__":
    main()
