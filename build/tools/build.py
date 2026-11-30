#
# build.py - Скрипт системы сборки.
#
# Этот скрипт должен быть запущен в каталоге "<build-dir>/tools/"
#
# [ C-Program-Framework BuildSystem for PC <v4.2.2> ]
#

VERSION = "4.2.2"


# Импортируем:
import os
import re
import sys
import glob
import json
import time
import shutil
import hashlib
import threading
import subprocess
from functools import partial
from threading import Thread, Lock
from concurrent.futures import ThreadPoolExecutor


# Класс глобальных переменных:
class Vars:
    # Конфигурация:
    prog_name:   str
    prog_icon:   str   # None | str.
    src_dp:      list  # src dirs (paths).
    build_dn:    str   # build dir name.
    bin_dn:      str   # bin dir name.
    obj_dn:      str   # obj dir name.
    libs_dn:     str   # libs dir name (in bin dir).
    build_lg:    bool  # Build logging.
    m_threads:   bool  # Multi-thread building.
    strip:       bool  # Strip.
    prog_perc:   bool  # Show progress in percent.
    con_dis:     bool  # Console disabled (for windows).
    defines:     list  # Defines on compilation.
    includes:    list  # Include dirs (paths).
    libraries:   list  # Libraries dirs (paths).
    libnames:    list  # Libraries names.
    embeds:      list  # Embed dirs (paths).
    optimiz:     str   # Code optimization level.
    std_c:       str   # Std C version.
    std_cpp:     str   # Std C++ version.
    comp_s:      str   # Assembler.
    comp_c:      str   # C Compiler.
    comp_cpp:    str   # C++ Compiler.
    linker:      str   # Linker.
    ld_file:     str   # Linker script.
    warnings:    list  # Warning flags.
    comp_fg_s:   list  # Assembler flags (during compiling).
    comp_fg_c:   list  # C flags (during compiling).
    comp_fg_cpp: list  # C++ flags (during compiling).
    link_fg:     list  # Linker flags (during linking).
    cmd_aft_bld: list  # Commands to run after build.

    # Прочее:
    config_file:   str  = "build/config.json"  # Путь до файла конфигурации (по умолчанию).
    config:        dict = {}      # Текст конфигурации.
    total_src:     list = []      # Список путей до исходников для компиляции.
    reset_build:   bool = False   # Сбросить сборку.
    log_queue:     list = []      # Очередь логов (стек).
    cpu_threads:   int  = 1       # Количество потоков процессора (хотя бы 1).

    compile_lock        = Lock()  # Блокировка счетчика.
    real_compiled: int  = 0       # Сколько реально скомпилировано.
    to_compile:    int  = 0       # Сколько должно быть скомпилировано.
    compile_done:  bool = False   # Компиляция завершена.

    autosave_stop  = threading.Event()  # Сигнал остановки автосохранения.
    compile_failed = threading.Event()  # Были ли ошибки при компиляции.
    compile_finished_lock    = Lock()   # Блокировка записи в словарь.
    metadata:          dict  = {}       # Старые метаданные.
    metadata_new:      dict  = {}       # Новые метаданные.
    metadata_dirty:    bool  = False    # Есть несохранённые изменения метаданных.
    n_sec_to_autosave: float = 1.0      # Автосохранение прогресса компиляции каждую секунду.

    analys_lock         = Lock()  # Блокировка счетчика.
    real_analysed: int  = 0       # Сколько реально анализировано.
    to_analys:     int  = 0       # Сколько должно быть анализировано.
    analys_done:   bool = False   # Анализ завершен.

    header_hash_cache: dict = {}  # Глобальный кэш хэшей заголовочных файлов.

    # Причины сброса сборки:
    build_cfgfail_except: str    # Причина ошибки.
    build_cfgfail: bool = False  # Ошибка конфигурации.
    build_clear:   bool = False  # Очистка сборки.
    build_no_meta: bool = False  # Отсутствует мета-файл.
    build_cfg_edt: bool = False  # Файл конфигурации редактирован.
    build_new_os:  bool = False  # Сборка на новой системе.
    build_new_os_info: dict = {"old": "UNK", "new": "UNK"}

    # Инициализировать переменные:
    @staticmethod
    def init_vars(config_path: str) -> None:
        try:
            with open(config_path, "r+", encoding="utf-8") as f:
                Vars.config = json.load(f)
        except json.decoder.JSONDecodeError:
            Vars.build_cfgfail_except = "Config file is broken!"
            Vars.build_cfgfail = True
        except Exception as error:
            Vars.build_cfgfail_except = f"Failed loading config file: {error}"
            Vars.build_cfgfail = True

        # Заполняем поля данными:
        Vars.prog_name   = Vars.config.get("program-name", "Undefined")
        Vars.prog_icon   = Vars.config.get("program-icon", None)
        Vars.src_dp      = Vars.config.get("source-dirs", ["src/"])
        Vars.build_dn    = Vars.config.get("build-dir", "build/")
        Vars.bin_dn      = Vars.config.get("bin-dir-name", "bin")
        Vars.obj_dn      = Vars.config.get("obj-dir-name", "obj")
        Vars.libs_dn     = Vars.config.get("libs-output", "")
        Vars.build_lg    = Vars.config.get("build-logging", True)
        Vars.m_threads   = Vars.config.get("multi-threads", True)
        Vars.strip       = Vars.config.get("strip", False)
        Vars.prog_perc   = Vars.config.get("progress-percent", True)
        Vars.con_dis     = Vars.config.get("console-disabled", False)
        Vars.defines     = Vars.config.get("defines", [])
        Vars.includes    = Vars.config.get("includes", [])
        Vars.libraries   = Vars.config.get("libraries", [])
        Vars.libnames    = Vars.config.get("libnames", [])
        Vars.embeds      = Vars.config.get("embeds", [])
        Vars.optimiz     = Vars.config.get("optimization", "-O2")
        Vars.std_c       = Vars.config.get("std-c", "c23")
        Vars.std_cpp     = Vars.config.get("std-cpp", "c++23")
        Vars.comp_s      = Vars.config.get("compiler-s", "gcc")
        Vars.comp_c      = Vars.config.get("compiler-c", "gcc")
        Vars.comp_cpp    = Vars.config.get("compiler-cpp", "g++")
        Vars.linker      = Vars.config.get("linker", "g++")
        Vars.ld_file     = Vars.config.get("ld-file", None)
        Vars.warnings    = Vars.config.get("warnings", [])
        Vars.comp_fg_s   = Vars.config.get("compile-flags-s", [])
        Vars.comp_fg_c   = Vars.config.get("compile-flags-c", [])
        Vars.comp_fg_cpp = Vars.config.get("compile-flags-cpp", [])
        Vars.link_fg     = Vars.config.get("linker-flags", [])
        Vars.cmd_aft_bld = Vars.config.get("commands-after-build", [])


# Отдельный поток для вывода логов компиляции:
def compile_log_thread() -> None:
    if Vars.to_compile == 0 or not Vars.build_lg: return
    compiled = 0  # Сколько было скомпилировано (логов компиляции).
    old_progress = ""

    # Пока мы не закончим компиляцию:
    start_time = time.time()
    while not Vars.compile_done:
        if Vars.log_queue:  # Если в очереди есть логи:
            compiled += 1
            target_num = f"[{compiled:{len(str(Vars.to_compile))}d}/{Vars.to_compile}]"
            print(f"\033[2K{target_num} {Vars.log_queue.pop(0)}")

        # Выводим прогресс компиляции:
        if Vars.prog_perc: progress = f"{Vars.real_compiled/Vars.to_compile*100:.1f}% done..."
        else: progress = f"{Vars.real_compiled} done of {Vars.to_compile}..."
        if old_progress != progress:
            print(f"Progress {progress}", end="\r", flush=True)
            old_progress = progress

        time.sleep(1/100)  # Интервал вывода и проверки.
    print("\r\033[2K", end="")  # Полностью очистить строку.
    if Vars.real_compiled == Vars.to_compile:
        print(f"\nCompilation finished: {time.time()-start_time:.2f}s")


# Вывести лог отладки сборки:
def log(msg: str, end: str = "\n") -> None:
    if not Vars.build_lg: return
    print(msg, end=end)


# Вывести лог отладки ошибки:
def log_error(msg: str, separator: bool = True) -> None:
    # if not Vars.build_lg: return
    print(f"BuildSystem: [!] Error: {msg}")
    if separator: log(f"{'-'*80}")
    os._exit(1)  # Жёстко останавливаем сборку.


# Обработать аргументы:
def handle_args() -> None:
    is_exit = False
    skip_next_arg = False
    for arg in sys.argv[1:]:
        if skip_next_arg: continue

        # Если передан флаг об очистке объектных файлов:
        if arg in ["-c", "-clear"]:
            Vars.build_clear = True
            Vars.reset_build = True

        # Если передан флаг для получения версии системы сборки:
        elif arg in ["-v", "-version"]:
            log(f"\nC-Program-Framework BuildSystem for PC <v{VERSION}>\n")
            is_exit = True

        # Если передан флаг файла конфигурации:
        elif arg in ["-cfg", "-config"]:
            Vars.config_file = sys.argv[sys.argv.index(arg)+1]
            skip_next_arg = True

        # Если передан флаг для получения помощи:
        elif arg in ["-h", "-help"]:
            log("\n"
                "+ List of arguments:\n"
                "| [ -c ] / [-clear] - Delete previous build and build it again (Build is running).\n|\n"
                "| [ -v ] / [-version] - Get version of the build system (Build is not start).\n|\n"
                "| [-cfg] / [-config] - Specify the build configuration file (Build is running).\n|\n"
                "| [ -h ] / [-help] - Get help with the startup arguments (Build is not start).\n+\n"
            )
            is_exit = True

        # Неизвестная команда:
        else: log(f"Unknown argument: \"{arg}\"")
    if is_exit: sys.exit(0)


# Получить хэш файла:
def get_file_hash(path: str) -> str | None:
    sha256 = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            return hashlib.file_digest(f, "md5").hexdigest()
        return sha256.hexdigest()
    except Exception: return None


# Глобальный кэш для всех заголовков:
def get_header_hash(path: str) -> float:
    # Возвращаем если уже есть в кэше:
    if path in Vars.header_hash_cache: return Vars.header_hash_cache[path]
    # Получаем, добавляем и возвращаем если нету:
    Vars.header_hash_cache[path] = get_file_hash(path)
    return Vars.header_hash_cache[path]


# Рекурсивно собирает все зависимости исходника (#include и #embed), включая вложенные:
def collect_all_includes(path: str, inc_dirs: list[str] = None, emb_dirs: list[str] = None,
                         _visited=None, _found=None) -> dict:
    path = os.path.abspath(path.strip('"'))

    if inc_dirs is None: inc_dirs = []
    if emb_dirs is None: emb_dirs = []
    if _visited is None: _visited = set()  # Нужен для предотвращения рекурсивных циклов.
    if _found is None: _found = {}         # Для уникальности зависимостей в результате.

    # Если файл уже посещён или не существует - пропускаем:
    if path in _visited or not os.path.isfile(path): return _found
    _visited.add(path)  # Добавляем в посещенные.

    src_dir = os.path.dirname(path)  # Директория текущего файла, нужна, чтобы искать локальные "файлы".

    try:
        # Чтение файла построчно:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                # Регулярка ищет #include/#embed вида "file" или <file>:
                match = re.search(r'^\s*#\s*(include|embed)\s*([<"])([^">]+)[">]', line)
                if not match: continue

                directive = match.group(1)         # "include" или "embed".
                is_local  = match.group(2) == '"'  # "file" ищется сначала рядом с текущим файлом, <file> - нет.
                name      = match.group(3)         # Имя из директивы (например, "../core/mm.h" или <gbuffer.frag>).
                dirs      = inc_dirs if directive == "include" else emb_dirs

                # Формируем возможные пути для поиска файла:
                candidate_paths = [os.path.abspath(os.path.join(d, name)) for d in dirs]
                if is_local: candidate_paths.insert(0, os.path.abspath(os.path.join(src_dir, name)))

                # Проверяем каждый возможный путь:
                for dep_path in candidate_paths:
                    if os.path.isfile(dep_path):
                        if dep_path in _found: break  # Уже есть в словаре.
                        _found[dep_path] = get_header_hash(dep_path)
                        # Внутрь заходим только для #include. Встраиваемый файл - это данные, а не код:
                        if directive == "include":
                            collect_all_includes(dep_path, inc_dirs, emb_dirs, _visited, _found)
                        break
    except Exception: pass
    return _found  # {путь_до_зависимости: её_хэш_сумма, ...}


# Функция для поиска всех файлов определённого формата:
def find_files(path: str, form: str) -> list:
    return [p.replace("\\", "/") for p in glob.glob(os.path.join(path, f"**/*.{form}"), recursive=True)]


# Генерируем уникальные имена объектных файлов с учётом пути:
def generate_obj_filename(path: str) -> str:
    path_hash = hashlib.md5(path.encode("utf-8")).hexdigest()[:16]
    name = os.path.splitext(os.path.basename(path))[0]
    return os.path.join(Vars.build_dn, Vars.obj_dn, f"{name}-{path_hash}.o")


# Получить метаинформацию:
def get_metainfo() -> dict:
    return {
        "os": sys.platform,
        "build-system-version": VERSION,
        "config": Vars.config,
    }


# Читаем мета-данные:
def load_metadata(file_path: str) -> dict:
    full_path = os.path.join(Vars.build_dn, Vars.obj_dn, file_path)
    if not os.path.isfile(full_path):
        with open(full_path, "w+", encoding="utf-8") as f:
            json.dump({
                "metainfo": get_metainfo(),
                "files": {}
            }, f, indent=4)
        Vars.build_no_meta = True
        Vars.reset_build = True
    try:
        with open(full_path, "r+", encoding="utf-8") as f:
            metadata = json.load(f)
    except Exception:
        # Если файл повреждён, то удаляем его и создаём новый:
        os.remove(full_path)
        metadata = load_metadata(full_path)
    # Если не указана версия системы сборки, или она не совпадает с этой - пересоздаём:
    if "build-system-version" not in metadata["metainfo"] or metadata["metainfo"]["build-system-version"] != VERSION:
        os.remove(full_path)
        metadata = load_metadata(full_path)
    return metadata


# Сохраняем мета-данные (атомарно: пишем во временный файл и подменяем им старый):
def save_metadata(file_path: str, data: dict, indent: int | None = 4) -> None:
    full_path = os.path.join(Vars.build_dn, Vars.obj_dn, file_path)
    tmp_path = full_path + ".tmp"
    with open(tmp_path, "w+", encoding="utf-8") as f:
        json.dump(data, f, indent=indent)
    os.replace(tmp_path, full_path)  # Прерывание сборки во время записи не повредит старый файл.


# Получить новые метаданные:
def get_new_metadata(all_files: list) -> dict:
    new_all_files = []

    # Отдельный поток для вывода прогресса анализа:
    def analysis_log_thread() -> None:
        if not Vars.build_lg: return
        old_progress = ""

        # Пока мы не закончим анализ:
        start_time = time.time()
        while not Vars.analys_done:
            # Выводим прогресс компиляции:
            if Vars.prog_perc: progress = f"{Vars.real_analysed/Vars.to_analys*100:.1f}% done..."
            else: progress = f"{Vars.real_analysed} done of {Vars.to_analys}..."
            if old_progress != progress:
                print(f"Analysis {progress}", end="\r", flush=True)
                old_progress = progress
            time.sleep(1/100)  # Интервал вывода и проверки.
        print("\r\033[2K", end="")  # Полностью очистить строку.
        if Vars.real_analysed == Vars.to_analys:
            print(f"Analysis deps finished: {time.time()-start_time:.2f}s")

    def find_deps(path: str) -> list:
        nonlocal new_all_files
        new_all_files.append([path, collect_all_includes(path, inc_dirs=Vars.includes, emb_dirs=Vars.embeds)])
        with Vars.analys_lock: Vars.real_analysed += 1

    # Поиск зависимостей исходников:
    Vars.to_analys = len(all_files)
    log_analysis_thread = Thread(target=analysis_log_thread, daemon=True)
    log_analysis_thread.start()
    if Vars.m_threads:
        # Создаём отдельные потоки для поиска:
        with ThreadPoolExecutor(max_workers=Vars.cpu_threads) as exc:
            exc.map(find_deps, all_files)
    else:
        # Просто ищем поочерёдно:
        for path in all_files: find_deps(path)
    Vars.analys_done = True
    log_analysis_thread.join()  # Ждём завершение вывода логов компиляции.

    return {
        "metainfo": get_metainfo(),
        "files": {
            # Путь_до_исходника: {"hash": хэш_файла, "headers": словарь_зависимостей. Ключ=путь, Значение=хэш}.
            f[0].strip('"'): {
                "hash": get_file_hash(f[0].strip('"')),
                "headers": f[1]
            } for f in new_all_files
        }
    }


# Поиск всех целевых файлов:
def find_all_target_files() -> dict:
    found_files = {}  # Найденные файлы (ключ - расширение. Ключи создаются автоматически).

    # Проходимся по всем папкам-исходникам:
    for src_dir in Vars.src_dp:
        if not os.path.isdir(src_dir):
            log_error(f"\nDirectory \"{src_dir}\" not found.")
            sys.exit()

        # Функция для поиска всех файлов с указанным расширением:
        def find_and_append(src_dir: str, format: str) -> None:
            if format not in found_files: found_files[format] = []  # Создаём ключ (расширение), если его нет.
            for f in find_files(src_dir, format):
                if f"\"{f}\"" not in found_files[format]: found_files[format].append(f"\"{f}\"")

        # Ищем и сохраняем пути до найденных файлов:
        find_and_append(src_dir, "s")    # [Assembler].
        find_and_append(src_dir, "c")    # [C].
        find_and_append(src_dir, "cpp")  # [C++].
        # <-- Вы можете добавить свой формат сюда.
        # !ВАЖНО! После добавления нового формата, не забудьте отредактировать функцию `compile_file()`
        # добавив новое условие для обработки и компиляции вашего формата!
    return found_files


# Ищем необходимые динамические библиотеки:
def find_dynamic_libs() -> list:
    if sys.platform.startswith("win32") or sys.platform.startswith("cygwin"): exts = ["dll"]
    elif sys.platform.startswith("linux"): exts = ["so"]
    elif sys.platform.startswith("darwin"): exts = ["dylib", "framework"]
    else: exts = ["dll", "so", "dylib"]
    libnames_clean, result = [name.lower().lstrip("lib") for name in Vars.libnames], []
    for libdir in Vars.libraries:
        for ext in exts:
            for full_path in find_files(libdir, ext):
                name = os.path.basename(full_path).lower()
                if name.endswith(f".{ext}"): name = name[:-(len(ext)+1)]
                if name.startswith("lib"): name = name[3:]
                if name in libnames_clean: result.append(full_path)
    return result


# Проверяем папки сборки:
def check_dirs() -> None:
    # Создаём папку объектов если её нет:
    obj_full_dn = os.path.join(Vars.build_dn, Vars.obj_dn)
    if not os.path.isdir(obj_full_dn): os.mkdir(obj_full_dn)

    # Создаём папку бинара (пересоздаём при существовании):
    bin_full_dn = os.path.join(Vars.build_dn, Vars.bin_dn)
    if os.path.isdir(bin_full_dn): shutil.rmtree(bin_full_dn)
    os.mkdir(bin_full_dn)


# Проверяем изменение конфига:
def check_configs() -> None:
    # Если конфиги разные, надо сбросить сборку:
    if ("config" not in Vars.metadata["metainfo"]) or ("config" not in Vars.metadata_new["metainfo"]) or \
            (Vars.metadata["metainfo"]["config"] != Vars.metadata_new["metainfo"]["config"]):
        Vars.build_cfg_edt = True
        Vars.reset_build = True


# Обрабатываем файлы:
def process_files() -> None:
    # Получаем поле метаинформации и файлов из метаданных:
    metainfo, files = Vars.metadata["metainfo"], Vars.metadata["files"]
    metainfo_new, files_new = Vars.metadata_new["metainfo"], Vars.metadata_new["files"]

    # Получаем имена операционных систем на которых производились сборки:
    m_os = metainfo.get("os")
    m_os_new = metainfo_new.get("os")

    # Находим измененные, новые и удаленные файлы:
    meta_changed, meta_added = [], []
    for path, data_new in files_new.items():
        hash_new, headers_new = data_new["hash"], data_new["headers"]
        if path not in files:
            meta_added.append(path)
            continue

        # Проверяем хэш исходника:
        changed = False
        hash_old, headers_old = files[path]["hash"], files[path]["headers"]
        if hash_old != hash_new: changed = True
        else:  # Иначе проверяем хэш заголовков:
            for h, hhash in headers_new.items():
                if h not in headers_old or headers_old[h] != hhash:
                    changed = True
                    break

        # Если файл изменился, добавляем его в список изменённых:
        if changed: meta_changed.append(path)
    total_src = meta_added+meta_changed

    # Удаляем все объектные файлы, если прошлая сборка была сделана на другой системе:
    obj_full_dn = os.path.join(Vars.build_dn, Vars.obj_dn)
    if m_os != m_os_new:
        Vars.build_new_os = True
        Vars.build_new_os_info["old"] = m_os
        Vars.build_new_os_info["new"] = m_os_new
        Vars.reset_build = True

    # Сбрасываем сборку путём удаления всех объектных файлов:
    if Vars.reset_build:
        Vars.metadata["files"] = {}
        for file in os.listdir(obj_full_dn):
            if file.endswith(".o"): os.remove(os.path.join(obj_full_dn, file))

    # Список всех актуальных .o файлов:
    obj_files = {  # [(Обработанное имя исходника в .o формате):(Полный путь к исходнику)].
        generate_obj_filename(path): path
        for path in files_new
    }

    # Удаление .o файлов, исходников которых больше нет:
    # Пометка: Проверяем существующие .o файлы (с обработанным именем) на отсутствие в obj_files.
    for obj in [os.path.join(obj_full_dn, f) for f in os.listdir(obj_full_dn)
                if f.endswith(".o") and f != "icon.o"]:
        if obj not in obj_files and os.path.isfile(obj):
            os.remove(obj)

    # Проверка на отсутствующие .o файлы:
    for obj_path, src_path in obj_files.items():
        # Если исходника нет в массиве исходников и файл .o исходника отсутствует:
        if src_path not in total_src and not os.path.isfile(obj_path):
            total_src.append(src_path)
    Vars.total_src = total_src  # Обновляем массив исходников.
    Vars.total_src.sort(key=os.path.getsize, reverse=True)  # Сортируем файлы от больших к меньшим.


# Записать compile_commands.json (точные команды компиляции для подсветки ошибок в редакторе):
def write_compile_commands(all_files: list, compile_flags: list) -> None:
    entries = []
    for path in all_files:
        path = path.strip('"')
        ext = os.path.splitext(path)[1]
        if ext == ".c":
            comp, std, other = Vars.comp_c, f"-std={Vars.std_c}", Vars.comp_fg_c
        elif ext == ".cpp":
            comp, std, other = Vars.comp_cpp, f"-std={Vars.std_cpp}", Vars.comp_fg_cpp
        else: continue  # Ассемблер редактору не нужен.
        args = [comp, std] + compile_flags + other + ["-c", path, "-o", generate_obj_filename(path)]
        entries.append({
            "directory": os.getcwd(),  # Корень проекта. Пути в командах считаются от него.
            "file": path,
            "arguments": [a for a in args if a],
        })
    with open(os.path.join(Vars.build_dn, "compile_commands.json"), "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=4)


# Пересоздать иконку для системы виндовс:
def recreate_windows_icon() -> None:
    try:
        obj_full_dn = os.path.join(Vars.build_dn, Vars.obj_dn)

        # Удаляем файлы иконок из папки объектов:
        if os.path.isdir(obj_full_dn):
            [os.remove(os.path.join(obj_full_dn, f))
            for f in os.listdir(obj_full_dn)
            if f.endswith(".ico")]

        # Создаём .o файл иконки если это Windows система:
        icon_rc_path = os.path.join(obj_full_dn, "icon.rc")
        if sys.platform == "win32" and Vars.prog_icon is not None and os.path.isfile(Vars.prog_icon):
            with open(icon_rc_path, "w+", encoding="utf-8") as f:
                f.write(f"IDI_ICON1 ICON \"{os.path.basename(Vars.prog_icon)}\"")
            shutil.copy(f"{Vars.prog_icon}", os.path.join(obj_full_dn))
            subprocess.run(["windres", icon_rc_path, os.path.join(obj_full_dn, 'icon.o')], check=True)

        # Если не Windows или null иконка, то удаляем объект иконки:
        elif os.path.isfile(os.path.join(obj_full_dn, "icon.o")):
            os.remove(os.path.join(obj_full_dn, "icon.o"))
        if os.path.isfile(icon_rc_path): os.remove(icon_rc_path)
    except Exception as error:
        log_error(f"Recreate icon for windows: {error}")


# Сбросить накопленные метаданные на диск (если есть изменения):
def flush_metadata() -> None:
    with Vars.compile_finished_lock:
        if not Vars.metadata_dirty: return
        data = json.dumps(Vars.metadata)
        Vars.metadata_dirty = False
    # Запись на диск уже без лока, чтобы не тормозить компиляцию:
    full_path = os.path.join(Vars.build_dn, Vars.obj_dn, "metadata.json")
    with open(full_path + ".tmp", "w", encoding="utf-8") as f: f.write(data)
    os.replace(full_path + ".tmp", full_path)


# Поток автосохранения прогресса компиляции:
def autosave_thread() -> None:
    # wait() вернёт True сразу при выставлении события, иначе через N секунд вернёт False:
    while not Vars.autosave_stop.wait(Vars.n_sec_to_autosave):
        flush_metadata()


# Сохранить скомпилированные файлы:
def save_compiled_files(file_path: str) -> None:
    Vars.metadata["metainfo"] = Vars.metadata_new["metainfo"]
    Vars.metadata["files"][file_path] = Vars.metadata_new["files"][file_path]
    Vars.metadata_dirty = True


# Компилировать файл:
def compile_file(file_path: str, compile_flags: list) -> None:
    try:
        file_format = os.path.splitext(file_path)[1]
        # [Assember]:
        if file_format in [".s", ".S"]:
            comp_flag   = f"{Vars.comp_s}"
            std_flag    = ""
            other_flags = Vars.comp_fg_s
        # [C]:
        elif file_format in [".c"]:
            comp_flag   = f"{Vars.comp_c}"
            std_flag    = f"-std={Vars.std_c}"
            other_flags = Vars.comp_fg_c
        # [C++]:
        elif file_format in [".cpp"]:
            comp_flag   = f"{Vars.comp_cpp}"
            std_flag    = f"-std={Vars.std_cpp}"
            other_flags = Vars.comp_fg_cpp
        """
        # [Новый формат]:
        elif file_format in ["формат_1", "формат_2", ...]:
            comp_flag   = Компилятор.
            std_flag    = При необходимости, укажите стандарт (если это C/C++ подобное).
            other_flags = Флаги компиляции вашего формата.
        """
        # <-- ОБЯЗАТЕЛЬНО ДОБАВЬТЕ ТУТ УСЛОВИЯ ДЛЯ КОМПИЛЯЦИИ НОВЫХ ФОРМАТОВ ФАЙЛОВ (по аналогии условий выше)!!!

        Vars.log_queue.append(f"{file_path}")

        # Компилируем:
        flags = compile_flags + other_flags
        args = [comp_flag, std_flag] + flags + ["-c", file_path, "-o", generate_obj_filename(file_path)]
        subprocess.run([a for a in args if a], text=True, check=True)

        with Vars.compile_lock: Vars.real_compiled += 1
        with Vars.compile_finished_lock: save_compiled_files(file_path)  # Сохраняем только успешно собранные файлы.
    except subprocess.CalledProcessError:
        Vars.compile_failed.set()  # Устанавливаем флаг о неудачном компилировании.
    except Exception as error:
        log(f"\nBuildSystem: [!] Error while compiling \"{file_path}\": {error}")
        Vars.compile_failed.set()


# Линковать объектные файлы в один исполняемый файл:
def link_files(linker_flags: list, linker_lib_flags: list) -> None:
    try:
        obj_full_dn = os.path.join(Vars.build_dn, Vars.obj_dn)
        prog_full_path = os.path.join(Vars.build_dn, Vars.bin_dn, Vars.prog_name)
        obj_files = glob.glob(f"{obj_full_dn}/**/*.o", recursive=True)

        # Записываем список объектных файлов в response-файл (обходим лимит длины командной строки):
        rsp_path = os.path.join(obj_full_dn, "objects.txt")
        with open(rsp_path, "w", encoding="utf-8") as f:
            for obj in obj_files: f.write(f"\"{obj.replace(chr(92), '/')}\"\n")

        # Линкуем:
        start_time = time.time()
        log("Linking files... ", end="\r")
        args = [Vars.linker] + linker_flags + [f"@{rsp_path}"] + linker_lib_flags + ["-o", prog_full_path]
        subprocess.run([a for a in args if a], check=True)
        log(f"\033[2KLinking finished: {time.time()-start_time:.2f}s")
    except subprocess.CalledProcessError as error:
        log_error(f"Linker returned status: {error.returncode}")
    except Exception as error:
        log_error(f"Linker: {error}")


# Копируем необходимые библиотеки в папку бинара:
def copy_libs(all_libs: list) -> None:
    try:
        full_libs_dn = os.path.normpath(os.path.join(Vars.build_dn, Vars.bin_dn, Vars.libs_dn))
        if not os.path.isdir(full_libs_dn): os.makedirs(full_libs_dn, exist_ok=True)
        start_time = time.time()
        log("Copying dynamic libraries... ", end="\r")
        for path in all_libs:
            if os.path.isfile(path): shutil.copy2(path, full_libs_dn)
        log(f"\033[2KCopying libs finished: {time.time()-start_time:.2f}s")
    except Exception as error:
        log_error(f"Copying libs: {error}")


# Основная функция:
def main() -> None:
    # Обработать аргументы:
    handle_args()

    os.chdir("../../")  # Переходим в корневую директорию из "<build-dir>/tools/".
    Vars.init_vars(Vars.config_file)  # Инициализируем переменные.

    # Проверяем папки сборки:
    check_dirs()

    Vars.metadata = load_metadata("metadata.json")  # Читаем мета-данные.
    Vars.cpu_threads = os.cpu_count()  # Узнаем количество ядер.

    # Проверяем на ошибку конфиг файла:
    if Vars.build_cfgfail: log_error(Vars.build_cfgfail_except, False)

    # Поиск всех целевых файлов:
    found_files = find_all_target_files()
    all_files = [file for ftype in found_files.values() for file in ftype]

    # Поиск всех динамических библиотек:
    all_libs = find_dynamic_libs()

    # Генерация флагов сборки:
    defines         = [f"-D{d}" for d in Vars.defines if d]
    includes        = [f"-I{i}" for i in Vars.includes if i]
    libraries_flags = [f"-L{p}" for p in Vars.libraries if p]
    libnames_flags  = [f"-l{n}" for n in Vars.libnames if n]
    embeds          = [f"--embed-dir={e}" for e in Vars.embeds if e]
    strip_flag      = ("-Wl,-x" if sys.platform == "darwin" else "-s") if Vars.strip else ""
    disconsole_flag = "-mwindows" if Vars.con_dis and sys.platform == "win32" else ""
    ld_file         = [f"-T{Vars.ld_file}" if Vars.ld_file else ""]

    # Флаги компиляции и линковки:
    compile_flags    = [Vars.optimiz] + defines + includes + embeds + Vars.warnings
    linker_flags     = [Vars.optimiz] + [f for f in [strip_flag, disconsole_flag] if f] + ld_file + Vars.link_fg
    linker_lib_flags = libraries_flags + libnames_flags
    write_compile_commands(all_files, compile_flags)

    # Собираем программу:
    try:
        # Первая часть вывода информации:
        start_time = time.time()
        log(f"{' BUILDING THE PROJECT ':-^80}")
        # log(f"Compile flags: \"{' '.join([f for f in compile_flags if f])}\"")
        # log(f"Linker flags: \"{' '.join([f for f in linker_flags+linker_lib_flags if f])}\"")
        if all_libs: log(f"Dynamic libs ({len(all_libs)}): [{', '.join([os.path.basename(f) for f in all_libs])}]")
        if Vars.m_threads: log(f"Using {Vars.cpu_threads} cpu threads.")

        # Получаем новый metadata (+ анализируем зависимости исходников):
        Vars.metadata_new = get_new_metadata(all_files)

        # Проверяем конфиги:
        check_configs()

        # Обрабатываем файлы:
        process_files()

        # Вторая часть вывода информации:
        if Vars.build_clear: log(f"[!] Used clear flag for reset build.")
        if Vars.build_no_meta: log(f"[!] File not found \"metadata.json\".")
        if Vars.build_cfg_edt: log(f"[!] Build config edited.")
        if Vars.build_new_os:
            old_os, new_os = Vars.build_new_os_info["old"], Vars.build_new_os_info["new"]
            log(f"[!] Build on a new system. Previous OS: {old_os}, Current OS: {new_os}")
        if Vars.reset_build: log(f"Recompiling all files (build reseted).")
        log(f"{' '*20}{'~<[PROCESS]>~':-^40}{' '*20}")

        # Пересоздать иконку для системы виндовс:
        recreate_windows_icon()

        # Компиляция исходников:
        autosave = Thread(target=autosave_thread, daemon=True)
        autosave.start()
        Vars.to_compile = len(Vars.total_src)
        log_compile_thread = Thread(target=compile_log_thread, daemon=True)
        log_compile_thread.start()
        if Vars.m_threads:
            # Создаём отдельные потоки для компиляции:
            with ThreadPoolExecutor(max_workers=Vars.cpu_threads) as exc:
                exc.map(partial(compile_file, compile_flags=compile_flags), Vars.total_src)
        else:
            # Просто компилируем поочередно:
            for path in Vars.total_src:
                compile_file(path, compile_flags)
        Vars.compile_done = True  # Все потоки компиляции завершены. Счетчик компиляции должен быть обновлен.
        Vars.autosave_stop.set()  # Будим поток автосохранения, чтобы не ждать остаток секунды.
        log_compile_thread.join()
        autosave.join()
        flush_metadata()  # Дописываем то, что накопилось за последнюю секунду.

        # Проверяем компиляцию:
        if Vars.compile_failed.is_set():
            log_error(f"Uncompiled files: {Vars.to_compile - Vars.real_compiled}.")

        # Линкуем все объектные файлы в один исполняемый:
        link_files(linker_flags, linker_lib_flags)

        # Копируем необходимые библиотеки в папку бинара:
        if all_libs: copy_libs(all_libs)
        log(f"Build finished: {time.time()-start_time:.2f}s")

        # Сохраняем мета-данные в случае удачной сборки:
        save_metadata("metadata.json", Vars.metadata_new, indent=None)

        log(f"{'-'*80}")

        # Выполняем команды после сборки по очереди:
        if Vars.cmd_aft_bld: print("")
        for command in Vars.cmd_aft_bld:
            subprocess.run(command, text=True, check=True, shell=True)
    except Exception as error:
        log_error(f"{error}")


# Если этот скрипт запускают:
if __name__ == "__main__":
    main()
