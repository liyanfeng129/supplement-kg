"""repositories/idisk (spec 0013): read_release reads the release as published.

The release is redirected by patching `paths.IDISK_ROOT` to a tiny hand-made copy.
"""

from __future__ import annotations

from engine.repositories.idisk import loader, paths


def test_release_reads_as_published_with_dsld_ids_split(tmp_path, monkeypatch):
    (tmp_path / "Entity").mkdir()
    (tmp_path / "Relation").mkdir()
    headers = {
        "DSI.csv": "iDISK_ID,Name,CUI,Safety\nDSI000001,Melatonin,C0025219,\n",
        "DSP.csv": 'iDISK_ID,Name,NHP_ID,DSLD_ID,Purpose\nDSP000001,Sleep,, | 34066 | 73755,"helps, sleep"\n',
        "Dis.csv": "iDISK_ID,Name,CUI\n", "SS.csv": "iDISK_ID,Name,CUI\n", "D.csv": "iDISK_ID,Name,CUI\n",
    }
    for name, text in headers.items():
        (tmp_path / "Entity" / name).write_text(text)
    (tmp_path / "Relation" / "dsp_dsi.csv").write_text("DSP,Relation,DSI,Source\nDSP000001,has_ingredient,DSI000001,NHP, DSLD\n".replace("NHP, DSLD", '"NHP, DSLD"'))
    for name, cols in (("dsi_dis.csv", "DSI,Relation,Dis,Source"), ("dsi_ss.csv", "DSI,Relation,SS,Source"), ("dsi_d.csv", "DSI,Relation,D,Source")):
        (tmp_path / "Relation" / name).write_text(cols + "\n")
    monkeypatch.setattr(paths, "IDISK_ROOT", tmp_path)

    release = loader.read_release()

    dsi, dsp = release.entities
    assert (dsi.idisk_id, dsi.type, dsi.name, dsi.cui, dsi.columns) == ("DSI000001", "DSI", "Melatonin", "C0025219", {"Safety": ""})
    assert dsp.columns == {"NHP_ID": "", "DSLD_ID": (34066, 73755), "Purpose": "helps, sleep"}
    assert dsp.cui is None
    (relation,) = release.relations
    assert (relation.start, relation.type, relation.end, relation.source) == ("DSP000001", "has_ingredient", "DSI000001", "NHP, DSLD")
