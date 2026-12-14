import hashlib as hl
import os


def calculate_sha256(path, chunk_size=4096):
    h = hl.sha256()
    with open(path, 'rb') as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def verify_file(path, expected_hash, chunk_size=4096):

    try:
        actual_hash = calculate_sha256(path, chunk_size=chunk_size)
    except FileNotFoundError:
        print("File not found.")
        return False
    
    expected_hash = expected_hash.strip().lower()

    print(f"Sender   hash is: {expected_hash}")
    print(f"Receiver hash is: {actual_hash}")
    return actual_hash == expected_hash     # should be true if they're identical


def build_status(filename, ok):
    if ok:
        return f"FILE_OK|{filename}"
    else:
        return f"FILE_ERROR|{filename}"


def get_file_metadata(path):
    basename = os.path.basename(path)
    size = os.path.getsize(path)
    sha256 = calculate_sha256(path)

    return basename, size, sha256

    