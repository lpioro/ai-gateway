import io
from fastapi.testclient import TestClient
from app import main

HEADERS={"X-Gateway-Password":"test-secret-strong-password"}


def test_knowledge_lifecycle_and_approval(tmp_path, monkeypatch):
    monkeypatch.setattr(main,"DB",tmp_path/"knowledge.db")
    with TestClient(main.app) as c:
        assert c.get("/api/knowledge",params={"project_id":"bad"}).status_code==401
        project=c.post("/api/projects",headers=HEADERS,json={"name":"Dokumentacja"}).json()["id"]
        pasted=c.post("/api/knowledge/paste",headers=HEADERS,json={
            "project_id":project,"title":"Instrukcja systemu",
            "content":"Uruchomienie systemu polega na wystartowaniu usługi systemd. " * 30})
        assert pasted.status_code==201,pasted.text
        sid=pasted.json()["id"]
        assert pasted.json()["status"]=="pending"
        listing=c.get("/api/knowledge",headers=HEADERS,params={"project_id":project})
        assert len(listing.json())==1
        assert listing.json()[0]["chunks"]>=1
        assert c.post("/api/knowledge/search",headers=HEADERS,json={
            "project_id":project,"question":"uruchomienie usługi"}).json()
        before=c.post("/api/context/preview",headers=HEADERS,json={
            "project_id":project,"question":"Jak wygląda uruchomienie systemu?"}).json()
        assert not before["sources"]
        reviewed=c.patch("/api/knowledge/"+sid,headers=HEADERS,params={"project_id":project},
                         json={"status":"approved"})
        assert reviewed.status_code==200
        after=c.post("/api/context/preview",headers=HEADERS,json={
            "project_id":project,"question":"Jak wygląda uruchomienie systemu?"}).json()
        assert after["sources"]
        assert "Instrukcja systemu" in after["system_message"]
        assert c.get("/api/knowledge/"+sid,headers=HEADERS,params={"project_id":project}).json()["text"]
        assert c.delete("/api/knowledge/"+sid,headers=HEADERS,params={"project_id":project}).status_code==200
        assert c.get("/api/knowledge/"+sid,headers=HEADERS,params={"project_id":project}).status_code==404
        after_delete=c.post("/api/context/preview",headers=HEADERS,json={
            "project_id":project,"question":"uruchomienie systemu"}).json()
        assert not after_delete["sources"]


def test_upload_validation_and_project_scoping(tmp_path, monkeypatch):
    monkeypatch.setattr(main,"DB",tmp_path/"files.db")
    with TestClient(main.app) as c:
        pid=c.post("/api/projects",headers=HEADERS,json={"name":"Pliki"}).json()["id"]
        other=c.post("/api/projects",headers=HEADERS,json={"name":"Inny"}).json()["id"]
        response=c.post("/api/knowledge/upload",headers=HEADERS,data={"project_id":pid},
                        files={"file":("notes.md",b"# Procedura\n\nKontrola jakosci magazynu i logistyki.","text/markdown")})
        assert response.status_code==201,response.text
        sid=response.json()["id"]
        assert not c.get("/api/knowledge",headers=HEADERS,params={"project_id":other}).json()
        assert c.get("/api/knowledge/"+sid,headers=HEADERS,params={"project_id":other}).status_code==404
        bad=c.post("/api/knowledge/upload",headers=HEADERS,data={"project_id":pid},
                   files={"file":("run.sh",b"echo forbidden","text/plain")})
        assert bad.status_code==422
        huge=c.post("/api/knowledge/upload",headers=HEADERS,data={"project_id":pid},
                    files={"file":("huge.txt",b"x"*(5*1024*1024+1),"text/plain")})
        assert huge.status_code==413
        assert c.post("/api/knowledge/paste",headers=HEADERS,json={
            "project_id":other,"title":"Bez projektu","content":"xyz"}).status_code==201


def test_pdf_and_docx_text_extraction():
    from docx import Document
    from app import knowledge
    doc=Document()
    doc.add_paragraph("Instrukcja dokumentacji projektu")
    data=io.BytesIO()
    doc.save(data)
    assert "Instrukcja dokumentacji" in knowledge.extract("note.docx",data.getvalue())
    from pypdf import PdfWriter
    pdf=PdfWriter()
    pdf.add_blank_page(width=200,height=200)
    data=io.BytesIO()
    pdf.write(data)
    try:
        knowledge.extract("empty.pdf",data.getvalue())
    except ValueError as exc:
        assert "Brak tekstu" in str(exc)
    else:
        assert False,"PDF bez tekstu powinien być odrzucony"


def test_knowledge_ui():
    with TestClient(main.app) as c:
        html=c.get("/").text
        for marker in ('id="knowledgePaste"','id="knowledgeFile"',
                       'id="knowledgeUpload"','id="knowledgeSources"',
                       'id="knowledgeSearch"','id="knowledgePreview"'):
            assert marker in html


def test_retrieval_inspector_explains_approval_and_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(main,"DB",tmp_path/"inspector.db")
    with TestClient(main.app) as client:
        project=client.post("/api/projects",headers=HEADERS,json={"name":"Inspekcja"}).json()["id"]
        approved=client.post("/api/knowledge/paste",headers=HEADERS,json={
            "project_id":project,"title":"Instrukcja uruchomienia",
            "content":"Uruchomienie serwera wymaga systemd i kontroli dziennika." * 12}).json()["id"]
        pending=client.post("/api/knowledge/paste",headers=HEADERS,json={
            "project_id":project,"title":"Wersja robocza",
            "content":"Uruchomienie serwera wykonaj po weryfikacji." * 10}).json()["id"]
        assert client.post("/api/knowledge/inspect",json={
            "project_id":project,"question":"uruchomienie"}).status_code==401
        before=client.post("/api/knowledge/inspect",headers=HEADERS,json={
            "project_id":project,"question":"uruchomienie"}).json()
        assert before["selected_count"]==0
        assert all(m["reason"]=="pending_approval" for m in before["matches"])
        assert "selected_text" not in before
        client.patch("/api/knowledge/"+approved,headers=HEADERS,params={"project_id":project},
                     json={"status":"approved"})
        after=client.post("/api/knowledge/inspect",headers=HEADERS,json={
            "project_id":project,"question":"uruchomienie"}).json()
        assert after["selected_count"]>=1
        assert any(m["included"] and m["source_id"]==approved for m in after["matches"])
        assert any(m["reason"]=="pending_approval" and m["source_id"]==pending for m in after["matches"])
        preview=client.post("/api/context/preview",headers=HEADERS,json={
            "project_id":project,"question":"uruchomienie"}).json()
        assert {s["source_id"] for s in preview["sources"]}=={
            m["source_id"] for m in after["matches"] if m["included"]}
        assert after["used_chars"]<=after["max_chars"]
        assert after["retrieval_type"]=="sqlite_fts5_bm25"
        wrong=client.post("/api/knowledge/inspect",headers=HEADERS,json={
            "project_id":"other","question":"uruchomienie"})
        assert wrong.status_code==404


def test_retrieval_inspector_UI():
    with TestClient(main.app) as client:
        html=client.get("/").text
        assert "knowledgeInspectorSummary" in html
        assert "/api/knowledge/inspect" in html
        assert "Dołączony do kontekstu" in html


def test_inspector_approved_match_not_hidden_by_many_pending(tmp_path, monkeypatch):
    monkeypatch.setattr(main,"DB",tmp_path/"pending-crowding.db")
    with TestClient(main.app) as client:
        project=client.post("/api/projects",headers=HEADERS,json={"name":"Dużo wersji roboczych"}).json()["id"]
        approved=client.post("/api/knowledge/paste",headers=HEADERS,json={
            "project_id":project,"title":"Właściwa instrukcja",
            "content":"obslugaZdarzenia xxxxx"}).json()["id"]
        client.patch("/api/knowledge/"+approved,headers=HEADERS,params={"project_id":project},
                     json={"status":"approved"})
        for n in range(16):
            client.post("/api/knowledge/paste",headers=HEADERS,json={
                "project_id":project,"title":f"Oczekująca wersja {n}",
                "content":"obslugaZdarzenia "*40})
        response=client.post("/api/knowledge/inspect",headers=HEADERS,json={
            "project_id":project,"question":"obslugaZdarzenia"})
        assert response.status_code==200
        result=response.json()
        assert any(m["included"] and m["source_id"]==approved for m in result["matches"])
        assert result["selected_count"]>=1
