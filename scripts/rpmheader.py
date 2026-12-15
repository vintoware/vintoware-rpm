"""Read an RPM's lead, signature and header over HTTP, without its payload.

Everything rpm and createrepo_c read from a package's metadata sits before the
payload, so a few hundred KB stand in for a file of any size. Used by
scripts/repodata.py and by update hooks of mirrored packages.
"""
import struct
import urllib.request

USER_AGENT = "vintoware-rpm"
LEAD_MAGIC = b"\xed\xab\xee\xdb"
HEADER_MAGIC = b"\x8e\xad\xe8\x01"
FIRST_READ = 256 << 10


def read_range(url, start, end, user_agent=USER_AGENT):
    """Bytes [start, end) of url; the server must answer with partial content."""
    headers = {"User-Agent": user_agent, "Range": f"bytes={start}-{end - 1}"}
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
        if r.status != 206:
            raise SystemExit(f"{url}: no partial content for bytes {start}-{end} (HTTP {r.status})")
        data = r.read(end - start + 1)
    if len(data) != end - start:
        raise SystemExit(f"{url}: got {len(data)} bytes of {start}-{end}")
    return data


def header_only(url, size, user_agent=USER_AGENT):
    """The RPM at url (of size bytes) up to the start of its payload."""
    data = read_range(url, 0, min(FIRST_READ, size), user_agent)

    def need(end):
        nonlocal data
        if end > size:
            raise SystemExit(f"{url}: header runs past the end of the file")
        if end > len(data):
            data += read_range(url, len(data), end, user_agent)

    def header_end(start):
        need(start + 16)
        if data[start:start + 4] != HEADER_MAGIC:
            raise SystemExit(f"{url}: no RPM header at byte {start}")
        entries, data_len = struct.unpack(">II", data[start + 8:start + 16])
        return start + 16 + 16 * entries + data_len

    need(96)
    if data[:4] != LEAD_MAGIC:
        raise SystemExit(f"{url}: not an RPM")
    signature_end = header_end(96)
    end = header_end((signature_end + 7) & ~7)  # the signature is padded to 8 bytes
    need(end)
    return data[:end]
