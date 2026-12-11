"""Зеркалирование статической сборки на shared-хостинг по SFTP.

Заменяет rsync на хостинге без shell-доступа (Fornex, cPanel): докачивает изменённые
файлы, удаляет с сервера то, чего нет в сборке, исключения не трогает (.well-known).

Используется в .github/workflows/landing.yml и для ручного деплоя из репозитория:

    python scripts/deploy_sftp.py apps/landing/out --dry-run

Переменные окружения:

    SFTP_HOST         хост
    SFTP_USER         логин
    SFTP_KEY          приватный ключ целиком (секрет в CI) или SFTP_KEY_PATH — путь к файлу
    SFTP_PORT         порт SSH (по умолчанию 22)
    SFTP_REMOTE_PATH  корень сайта на сервере
    SFTP_EXCLUDE      через запятую относительные пути, которые не удалять (по умолчанию .well-known)
    SFTP_KNOWN_HOSTS  known_hosts с ключом хоста (по умолчанию системный ~/.ssh/known_hosts)
"""

import io
import os
import posixpath
import stat
import sys

import paramiko

FILE_MODE = 0o644


def env(name, default=None):
    value = os.environ.get(name, "").strip()
    if not value:
        if default is None:
            sys.exit(f"{name} is not set")
        value = default
    return value


def load_private_key():
    """Ключ из переменной (CRLF из секрета нормализуем) или из файла."""
    if env("SFTP_KEY", ""):
        text = env("SFTP_KEY")
    else:
        with open(os.path.expanduser(env("SFTP_KEY_PATH")), encoding="utf-8") as key_file:
            text = key_file.read()
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    return paramiko.Ed25519Key.from_private_key(io.StringIO(text))


def connect():
    client = paramiko.SSHClient()
    # Ключ хоста должен быть известен, иначе подключение отклоняется.
    client.load_system_host_keys(os.path.expanduser(env("SFTP_KNOWN_HOSTS", "~/.ssh/known_hosts")))
    client.connect(
        env("SFTP_HOST"),
        port=int(env("SFTP_PORT", "22")),
        username=env("SFTP_USER"),
        pkey=load_private_key(),
        look_for_keys=False,
        allow_agent=False,
        timeout=30,
    )
    client.get_transport().set_keepalive(30)
    return client


def local_files(root):
    """Относительные пути файлов сборки → локальный путь."""
    files = {}
    for directory, _subdirs, names in os.walk(root):
        for name in names:
            full = os.path.join(directory, name)
            files[os.path.relpath(full, root).replace(os.sep, "/")] = full
    return files


def remote_tree(sftp, root):
    """Что лежит на сервере: файлы и каталоги относительно корня."""
    files, dirs = {}, []
    pending = [""]
    while pending:
        prefix = pending.pop()
        try:
            entries = sftp.listdir_attr(posixpath.join(root, prefix) if prefix else root)
        except FileNotFoundError:
            if not prefix:
                sys.exit(f"{root} is not a directory on the server (check SFTP_REMOTE_PATH)")
            continue  # вложенный каталог исчез между листингом и чтением (ACME-челлендж AutoSSL)
        for entry in entries:
            path = posixpath.join(prefix, entry.filename) if prefix else entry.filename
            if stat.S_ISDIR(entry.st_mode):
                dirs.append(path)
                pending.append(path)
            elif not stat.S_ISLNK(entry.st_mode):
                files[path] = entry
    return files, dirs


def excluded(path, excludes):
    return any(path == item or path.startswith(item + "/") for item in excludes)


def mirror(sftp, local_root, remote_root, excludes, dry_run):
    wanted = local_files(local_root)
    present, remote_dirs = remote_tree(sftp, remote_root)

    # Страницы — последними: index.html не должен ссылаться на ещё не залитые чанки.
    puts = [
        rel
        for rel in sorted(wanted, key=lambda rel: (rel.endswith(".html"), rel))
        if rel not in present or present[rel].st_size != os.path.getsize(wanted[rel])
    ]
    deletes = [
        rel for rel in sorted(present, reverse=True) if rel not in wanted and not excluded(rel, excludes)
    ]

    for rel in puts:
        print(f"+ {rel}")
    for rel in deletes:
        print(f"- {rel}")
    if dry_run:
        print(f"dry-run: {len(puts)} to upload, {len(deletes)} to delete")
        return

    created = set()
    for rel in puts:
        # mkdir -p для каталога назначения, сверху вниз.
        ancestors = []
        directory = posixpath.dirname(rel)
        while directory and directory not in created:
            ancestors.append(directory)
            created.add(directory)
            directory = posixpath.dirname(directory)
        for parent in reversed(ancestors):
            try:
                sftp.mkdir(posixpath.join(remote_root, parent))
            except OSError:
                pass  # каталог уже есть
        remote_path = posixpath.join(remote_root, rel)
        sftp.put(wanted[rel], remote_path)
        sftp.chmod(remote_path, FILE_MODE)
    for rel in deletes:
        sftp.remove(posixpath.join(remote_root, rel))
    # Опустевшие каталоги убираем, начиная с вложенных.
    for directory in sorted(remote_dirs, key=lambda path: path.count("/"), reverse=True):
        if not excluded(directory, excludes):
            try:
                sftp.rmdir(posixpath.join(remote_root, directory))
            except OSError:
                pass  # каталог не пуст
    print(f"uploaded {len(puts)}, deleted {len(deletes)}")


def main():
    args = sys.argv[1:]
    dry_run = "--dry-run" in args
    paths = [arg for arg in args if not arg.startswith("--")]
    if len(paths) != 1 or not os.path.isdir(paths[0]):
        sys.exit(__doc__)
    excludes = [item.strip().strip("/") for item in env("SFTP_EXCLUDE", ".well-known").split(",") if item.strip()]
    client = connect()
    try:
        sftp = client.open_sftp()
        mirror(sftp, paths[0], env("SFTP_REMOTE_PATH").rstrip("/"), excludes, dry_run)
    finally:
        client.close()


if __name__ == "__main__":
    main()
