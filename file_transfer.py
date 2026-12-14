"""Upload, download and file listing for the TCP server (Person 4).

UPLOAD:
  Client -> UPLOAD <name>|<size>|<sha256>
  Server -> READY                  (أو ERROR|<CODE>)
  Client -> <size> bytes خام
  Server -> FILE_OK|<name>         (أو FILE_ERROR|<name> لو الهاش مش مطابق)

DOWNLOAD:
  Client -> DOWNLOAD <name>
  Server -> FILE_META|<name>|<size>|<sha256>   (أو ERROR|<CODE>)
  Server -> <size> bytes خام
  Client -> FILE_OK|<name>         (أو FILE_ERROR|<name>)

LIST_FILES:
  Server -> FILES|<name>|<size>|<name>|<size>...
"""

import os
import re

from config import CHUNK_SIZE, SERVER_FILES_DIR
from integrity import build_status, calculate_sha256, verify_file
from protocol import error, receive_exact, receive_message, send_message

MAX_FILE_SIZE = 1024 * 1024 * 1024  # 1 GB
MAX_NAME_LENGTH = 255
FORBIDDEN_CHARS = set('/\\|:*?"<>')
HASH_PATTERN = re.compile(r"[0-9a-f]{64}")


# ------------------------------------------------------- فحص الأمان

def is_safe_filename(name):
    """يرفض الاسم الفاضي والمسارات والحروف الممنوعة وملفات الـ .part."""
    if not isinstance(name, str) or not name:
        return False
    if len(name) > MAX_NAME_LENGTH or name != name.strip():
        return False
    if name in (".", "..") or name.endswith(".part"):
        return False
    if any(ch in FORBIDDEN_CHARS or ord(ch) < 32 for ch in name):
        return False
    return True


def resolve_server_file(name):
    """يرجّع المسار الكامل جوه server_files، أو None لو الاسم مش آمن."""
    if not is_safe_filename(name):
        return None
    base = os.path.realpath(SERVER_FILES_DIR)
    full = os.path.realpath(os.path.join(base, name))
    # فحص أخير: الملف لازم يكون مباشرة جوه server_files
    if os.path.dirname(full) != base:
        return None
    return full


def parse_upload_argument(argument):
    """يفكك '<name>|<size>|<sha256>' ويتحقق من كل جزء."""
    parts = argument.split("|")
    if len(parts) != 3:
        raise ValueError("expected name|size|sha256")

    name, size_text, digest = parts
    if not size_text.isdigit():
        raise ValueError("size must be a number")
    size = int(size_text)
    if size > MAX_FILE_SIZE:
        raise ValueError("file is too large")

    digest = digest.strip().lower()
    if not HASH_PATTERN.fullmatch(digest):
        raise ValueError("sha256 must be 64 hex characters")

    return name, size, digest


# ------------------------------------------------------- الرفع (UPLOAD)

def handle_upload(sock, buffer, argument, username, log):
    """يستقبل ملف من الكلاينت ويتحقق من سلامته."""
    # 1) نتأكد من البيانات قبل أي حاجة
    try:
        name, size, digest = parse_upload_argument(argument)
    except ValueError as exc:
        send_message(sock, error("BAD_UPLOAD_HEADER"))
        log.warning("Bad UPLOAD header from %s: %s", username, exc)
        return

    final_path = resolve_server_file(name)
    if final_path is None:
        send_message(sock, error("INVALID_NAME"))
        log.warning("UPLOAD rejected, invalid name %r from %s", name, username)
        return

    # 2) نحجز اسم الملف بشكل ذري: "xb" بتفشل لو الملف موجود، حتى لو اتعمل في نفس اللحظة
    try:
        with open(final_path, "xb"):
            pass
    except FileExistsError:
        send_message(sock, error("FILE_EXISTS"))
        log.warning("UPLOAD rejected, %s already exists", name)
        return

    # 3) الاسم محجوز لينا، نكتب في .part ونتحقق، وأي فشل يمسح كل حاجة
    part_path = final_path + ".part"
    success = False
    try:
        send_message(sock, "READY")

        with open(part_path, "wb") as f:
            remaining = size
            while remaining > 0:
                chunk = receive_exact(sock, buffer, min(CHUNK_SIZE, remaining))
                f.write(chunk)
                remaining -= len(chunk)

        if verify_file(part_path, digest):
            os.replace(part_path, final_path)  # بيكتب على الملف الفاضي اللي حجزناه بس
            success = True
            send_message(sock, build_status(name, True))
            log.info("UPLOAD ok: %s (%d bytes) from %s (sha256=%s)", name, size, username, digest)
        else:
            send_message(sock, build_status(name, False))
            log.warning("UPLOAD hash mismatch: %s from %s", name, username)
    finally:
        if os.path.exists(part_path):
            os.remove(part_path)
        if not success and os.path.exists(final_path):
            os.remove(final_path)

# ------------------------------------------------------- التنزيل (DOWNLOAD)

def handle_download(sock, buffer, argument, username, log):
    """يبعت ملف للكلاينت، ويستنى تأكيد منه إنه استلمه صح."""
    name = argument.strip()

    path = resolve_server_file(name)
    if path is None:
        send_message(sock, error("INVALID_NAME"))
        log.warning("DOWNLOAD rejected, invalid name %r from %s", name, username)
        return

    if not os.path.isfile(path):
        send_message(sock, error("FILE_NOT_FOUND"))
        log.warning("DOWNLOAD rejected, %s not found", name)
        return

    # الـ metadata الأول، وبعدين البايتات
    size = os.path.getsize(path)
    digest = calculate_sha256(path, CHUNK_SIZE)
    send_message(sock, f"FILE_META|{name}|{size}|{digest}")

    with open(path, "rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            sock.sendall(chunk)

    # الكلاينت لازم يرد بنتيجة الاستقبال
    reply = receive_message(sock, buffer)
    if reply == build_status(name, True):
        log.info("DOWNLOAD ok: %s (%d bytes) to %s (sha256=%s)", name, size, username, digest)
    elif reply == build_status(name, False):
        log.warning("DOWNLOAD hash mismatch on client: %s (%s)", name, username)
    else:
        log.warning("DOWNLOAD no confirmation from %s (got %r)", username, reply)


# ------------------------------------------------------- عرض الملفات

def list_server_files():
    """يرجّع [(اسم, حجم), ...] للملفات الآمنة فقط، مرتبة أبجدياً."""
    files = []
    for name in sorted(os.listdir(SERVER_FILES_DIR)):
        if name == ".gitkeep":
            continue
        path = os.path.join(SERVER_FILES_DIR, name)
        if is_safe_filename(name) and os.path.isfile(path):
            files.append((name, os.path.getsize(path)))
    return files


def build_file_list():
    """يبني الرد: FILES|name|size|name|size ..."""
    parts = []
    for name, size in list_server_files():
        parts.extend([name, str(size)])
    return "FILES|" + "|".join(parts)


def handle_list_files(sock, username, log):
    send_message(sock, build_file_list())
    log.info("LIST_FILES by %s", username)