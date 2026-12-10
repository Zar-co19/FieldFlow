"""FieldFlow absolute I/O address parser.

PCF8574: %I.0x20.0 / %Q.0x21.0
Native GPIO: %I.NIO1 ... %I.NIO8
"""
from dataclasses import dataclass
import re

_PCF_RE = re.compile(
    r"^%(?P<area>[IQ])\.(?P<device>0x[0-9a-fA-F]{1,2}|[0-9]{1,3})\.(?P<bit>[0-7])$",
    re.I,
)
_NIO_RE = re.compile(r"^%I\.(?P<name>NIO[1-8])$", re.I)


@dataclass(frozen=True)
class AbsoluteIOAddress:
    area: str
    device_address: int | None = None
    bit: int | None = None
    channel_name: str | None = None

    @property
    def is_native(self) -> bool:
        return self.channel_name is not None

    @property
    def canonical(self) -> str:
        if self.is_native:
            return f"%{self.area}.{self.channel_name}"
        return f"%{self.area}.0x{self.device_address:02X}.{self.bit}"

    @property
    def direction(self) -> str:
        return "INPUT" if self.area == "I" else "OUTPUT"


def parse_absolute_io_address(text: str) -> AbsoluteIOAddress:
    raw = str(text or "").strip()

    native = _NIO_RE.fullmatch(raw)
    if native:
        return AbsoluteIOAddress("I", channel_name=native.group("name").upper())

    match = _PCF_RE.fullmatch(raw)
    if not match:
        raise ValueError(
            f"Alamat '{raw}' tidak valid. Gunakan %I.NIO1, %I.0x20.0, atau %Q.0x21.0"
        )

    area = match.group("area").upper()
    device_text = match.group("device")
    address = int(device_text, 16) if device_text.lower().startswith("0x") else int(device_text)
    if not 0x20 <= address <= 0x27:
        raise ValueError("Alamat PCF8574 harus berada pada rentang 0x20–0x27")
    return AbsoluteIOAddress(area, address, int(match.group("bit")))
