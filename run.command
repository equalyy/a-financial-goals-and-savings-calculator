#!/bin/sh

fail() {
    printf '%s\n' "$1" >&2
    if [ -t 0 ]; then
        printf '%s' 'Нажмите Enter, чтобы закрыть окно. '
        IFS= read -r answer || :
    fi
    exit 1
}

cd -P "$(dirname "$0")" || fail 'Не удалось открыть папку проекта.'

venv_python=.venv/bin/python
python_release=3.13.17
framework_python=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3

find_python() {
    for candidate in "$(command -v python3)" "$(command -v python)" \
        /opt/homebrew/bin/python3 /usr/local/bin/python3 \
        /Library/Frameworks/Python.framework/Versions/*/bin/python3
    do
        # An empty path or unconfigured Apple developer-tools stub cannot run Python.
        [ -x "$candidate" ] || continue
        if [ "$candidate" = /usr/bin/python3 ] && [ -x /usr/bin/xcrun ]; then
            /usr/bin/xcode-select -p >/dev/null 2>&1 || continue
            candidate=$(/usr/bin/xcrun --find python3 2>/dev/null) || continue
            [ "$candidate" != /usr/bin/python3 ] || continue
        fi
        if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; then
            printf '%s\n' "$candidate"
            return 0
        fi
    done
    return 1
}

install_python() (
    filename="python-${python_release}-macos11.pkg"
    sha256=3053592af66128269efab37fe7851a4894920b27c442aeec99ce4d34d17c07e3
    temporary=$(mktemp -d "${TMPDIR:-/tmp}/savings-python.XXXXXX") || exit 1
    trap 'rm -rf "$temporary"' EXIT

    printf '%s\n' "Загружаю Python ${python_release} с python.org."
    /usr/bin/curl --fail --location --silent --show-error --retry 2 \
        "https://www.python.org/ftp/python/${python_release}/${filename}" \
        --output "$temporary/$filename" || exit 1
    (
        cd "$temporary" &&
        printf '%s  %s\n' "$sha256" "$filename" | /usr/bin/shasum -a 256 -c -
    ) || exit 1

    printf '%s\n' 'Установите Python в открывшемся окне, затем закройте установщик.'
    /usr/bin/open -n -W -a Installer "$temporary/$filename"
)

if ! "$venv_python" -c 'import sys; sys.exit(sys.version_info < (3, 11) or sys.prefix == sys.base_prefix)' >/dev/null 2>&1; then
    if ! base_python=$(find_python); then
        install_python || fail 'Не удалось открыть установщик Python.'
        base_python=$framework_python
        "$base_python" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1 ||
            fail 'Python не найден. Завершите установку Python и откройте run.command снова.'
    fi

    printf '%s\n' 'Создаю виртуальное окружение.'
    "$base_python" -m venv .venv || fail 'Не удалось создать виртуальное окружение.'
fi

if ! "$venv_python" -m pip --version >/dev/null 2>&1; then
    "$venv_python" -m ensurepip --upgrade || fail 'Не удалось подготовить pip.'
fi

printf '%s\n' 'Проверяю зависимости проекта.'
"$venv_python" -m pip --disable-pip-version-check install -r requirements.txt ||
    fail 'Не удалось установить зависимости проекта.'
"$venv_python" -m pip --disable-pip-version-check check ||
    fail 'Проверка зависимостей завершилась ошибкой.'

printf '%s\n' 'Оставьте это окно открытым. Для остановки нажмите Ctrl+C.'
"$venv_python" run.py --open-browser || fail 'Не удалось запустить калькулятор.'
