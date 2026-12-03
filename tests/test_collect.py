import gzip
import json

import httpx
import pytest

from llm_abstract_homogenization.collect.client import FetchError, PoliteClient
from llm_abstract_homogenization.collect.harvest import HarvestError, collect, harvest_pages, page_paths, parse_oai


def oai_page(handles, token=None):
    records = "".join(f"<record><header><identifier>{h}</identifier></header></record>" for h in handles)
    token_xml = f'<resumptionToken completeListSize="3">{token or ""}</resumptionToken>'
    return (
        f'<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><ListRecords>{records}{token_xml}'
        "</ListRecords></OAI-PMH>"
    ).encode()


def make_client(handler, **kwargs):
    kwargs.setdefault("sleep", lambda _: None)
    return PoliteClient(httpx.Client(transport=httpx.MockTransport(handler)), **kwargs)


def test_client_retries_timeouts_and_server_errors():
    answers = [httpx.ReadTimeout("slow"), httpx.Response(503), httpx.Response(200, content=b"ok")]

    def handler(request):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert make_client(handler).get("https://example.test/") == b"ok"


def test_client_does_not_retry_client_errors():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(404)

    with pytest.raises(FetchError, match="404"):
        make_client(handler).get("https://example.test/")
    assert len(calls) == 1


def test_client_gives_up_after_retries():
    with pytest.raises(FetchError, match="500"):
        make_client(lambda request: httpx.Response(500), retries=2).get("https://example.test/")


def test_oai_error_is_reported():
    xml = b'<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><error code="badArgument">no</error></OAI-PMH>'
    with pytest.raises(HarvestError, match="badArgument"):
        parse_oai(xml)


def test_harvest_resumes_after_interruption(tmp_path):
    def failing(request):
        if "resumptionToken" in request.url.params:
            return httpx.Response(404)
        return httpx.Response(200, content=oai_page(["a", "b"], token="xoai////2"))

    with pytest.raises(FetchError):
        harvest_pages(make_client(failing), tmp_path)

    requested = []

    def working(request):
        requested.append(dict(request.url.params))
        return httpx.Response(200, content=oai_page(["c"]))

    assert harvest_pages(make_client(working), tmp_path) == 3
    assert requested == [{"verb": "ListRecords", "resumptionToken": "xoai////2"}]
    assert [p.name for p in page_paths(tmp_path)] == ["page-00000.xml.gz", "page-00001.xml.gz"]
    assert b"<identifier>c</identifier>" in gzip.decompress(page_paths(tmp_path)[1].read_bytes())


def test_collect_writes_manifest_and_skips_finished_download(tmp_path):
    calls = []

    def handler(request):
        calls.append(request)
        path, params = request.url.path, request.url.params
        if path.endswith("/subcommunities"):
            body = {"_embedded": {"subcommunities": [{"handle": "10467/3144"}]}, "page": {"totalPages": 1}}
            return httpx.Response(200, json=body)
        if path.endswith("/search/objects"):
            return httpx.Response(200, json={"_embedded": {"searchResult": {"page": {"totalElements": 7}}}})
        if params["verb"] == "ListSets":
            xml = (
                '<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><ListSets><set>'
                "<setSpec>com_10467_3144</setSpec><setName>FEL</setName></set></ListSets></OAI-PMH>"
            )
            return httpx.Response(200, content=xml.encode())
        return httpx.Response(200, content=oai_page(["a"]))

    collect(make_client(handler), tmp_path)

    manifest = json.loads((tmp_path / "manifest.json").read_text("utf-8"))
    assert manifest["records"] == 1
    assert manifest["finished_at"]
    assert manifest["expected_counts"]["2024"] == {"bachelor": 7, "master": 7}
    assert json.loads((tmp_path / "faculties.json").read_text()) == ["com_10467_3144"]
    assert json.loads((tmp_path / "sets.json").read_text()) == {"com_10467_3144": "FEL"}

    count = len(calls)
    collect(make_client(handler), tmp_path)
    assert len(calls) == count
