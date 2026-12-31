import os, sqlite3, tempfile, unittest, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"source/backend"))
import unified_classical as u

class UnifiedClassical(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            db=sqlite3.connect(Path(folder)/"library.sqlite")
            db.executescript("""
            CREATE TABLE library_document(document_id,title,source_url,licence_name,licence_url,rights_notes,processing_status,rights_status,document_type);
            CREATE TABLE library_section(section_id,source_locator);
            CREATE TABLE library_passage(document_id,section_id,text_content);
            CREATE VIRTUAL TABLE search USING fts5(text_content,content='library_passage',content_rowid='rowid',tokenize='unicode61 remove_diacritics 2');
            """)
            for i, rights, kind in [(1,"OPEN_ACCESS_REUSE_ALLOWED","CLASSICAL_TEXT"),(2,"METADATA_ONLY","CLASSICAL_TEXT"),(3,"OPEN_ACCESS_REUSE_ALLOWED","JOURNAL_ARTICLE")]:
                db.execute("INSERT INTO library_document VALUES(?,?,?,?,?,?,?,?,?)",(i,"Fixture "+str(i),"https://example.org/source","CC BY-SA","https://creativecommons.org/licenses/by-sa/3.0/","Fixture attribution","INDEXED",rights,kind))
                db.execute("INSERT INTO library_section VALUES(?,?)",(i,"Ah.1.1.011a"))
                db.execute("INSERT INTO library_passage VALUES(?,?,?)",(i,i,"vāta वात rūkṣo"))
            db.execute("INSERT INTO search(search) VALUES('rebuild')")
            db.commit(); db.close()
            for q in ["Vata qualities","वात के गुण","Vata ke guna","Ah.1.1.011a"]:
                rows=u.snapshot_retrieve(folder,q)
                self.assertEqual(len(rows),1)
                self.assertEqual(rows[0]["source_file"],"Fixture 1")
                self.assertEqual(rows[0]["text"],"vāta वात rūkṣo")
                self.assertEqual(rows[0]["source_identifier"],"Ah.1.1.011a")
                self.assertTrue(rows[0]["licence_url"])
            self.assertEqual(u.snapshot_retrieve(folder,"unrelatedxyz"),[])
            with patch.dict(os.environ,{"AYURBIOME_RESTORED_LIBRARY":folder}):
                self.assertEqual(len(u.retrieve("Vata")),1)
    def test_postgres_route(self):
        with patch.dict(os.environ,{},clear=True),patch.object(u,"postgres_retrieve",return_value=[]) as p:
            self.assertEqual(u.retrieve("Vata"),[])
            p.assert_called_once_with("Vata",12)
    def test_missing_snapshot_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{"AYURBIOME_RESTORED_LIBRARY":folder}):
            with self.assertRaises(sqlite3.OperationalError):u.retrieve("Vata")
