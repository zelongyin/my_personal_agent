"""The owner's copies of linked Drive files (build.local_files, build.attach)."""
from apps.gdocs import build


def test_a_linked_drive_file_with_a_copy_gets_a_button_and_a_card(tmp_path):
    d = tmp_path / "sop" / "files" / "AbC-1"
    d.mkdir(parents=True)
    (d / "Apreo SEM instructions.pdf").write_bytes(b"%PDF-1.3 " + b"x" * 3000)
    files = build.local_files("sop", tmp_path)
    html = ('<p><a href="https://drive.google.com/file/d/AbC-1/view" rel="noopener noreferrer" target="_blank">manual</a> and '
            '<a href="https://drive.google.com/file/d/other/view" target="_blank">another</a></p>')
    out, found = build.attach(html, files)
    assert out.count('data-local="files/AbC-1/Apreo%20SEM%20instructions.pdf"') == 1 and "drive.google.com/file/d/AbC-1" in out
    assert found == [{"href": "files/AbC-1/Apreo%20SEM%20instructions.pdf", "name": "Apreo SEM instructions", "kind": "PDF", "size": "3 KB"}]
    assert build.attach(html, {}) == (html, [])


def test_a_copy_is_found_by_the_link_name_after_a_reupload(tmp_path):
    d = tmp_path / "sop" / "files"
    d.mkdir(parents=True)
    (d / "ApreoSEMStartup.pdf").write_bytes(b"%PDF-1.3 start")
    html = '<a href="https://drive.google.com/file/d/NEWID/view" target="_blank"><span>ApreoSEMStartup.pdf - Google Drive</span></a>'
    out, found = build.attach(html, build.local_files("sop", tmp_path))
    assert 'data-local="files/ApreoSEMStartup.pdf"' in out and found[0]["name"] == "Apreo SEM Startup"
