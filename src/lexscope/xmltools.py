"""XML van externe bronnen lezen, los van naamruimten en zonder DTD."""

from collections.abc import Iterator
from xml.etree import ElementTree

from lexscope.http import SourceError


def refuse_dtd(body: bytes) -> None:
    """Een DTD hoort niet in deze antwoorden en kan entiteiten misbruiken."""
    if b"<!DOCTYPE" in body or b"<!ENTITY" in body:
        raise SourceError("XML bevat een DTD")


def parse_xml(body: bytes) -> ElementTree.Element:
    refuse_dtd(body)
    try:
        return ElementTree.fromstring(body)
    except ElementTree.ParseError as exc:
        raise SourceError(f"ongeldige XML: {exc}") from exc


def local(element: ElementTree.Element) -> str:
    return element.tag.rpartition("}")[2]


def find(root: ElementTree.Element, name: str) -> Iterator[ElementTree.Element]:
    return (element for element in root.iter() if local(element) == name)


def texts(root: ElementTree.Element, name: str) -> list[str]:
    return [(element.text or "").strip() for element in find(root, name)]
