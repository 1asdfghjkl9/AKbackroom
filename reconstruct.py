import gzip, shutil, sys

# 从 index.html.gz 解压重建 index.html
try:
    with gzip.open('index.html.gz', 'rb') as fin:
        with open('index.html', 'wb') as fout:
            shutil.copyfileobj(fin, fout)
    # 校验
    d = open('index.html', 'rb').read()
    assert len(d) > 10_000_000, "reconstructed file too small"
    assert d.count(b'\x00') == 0, "null bytes found"
    assert d.rstrip().endswith(b'</html>'), "missing closing tag"
    print("OK size=%d null=%d" % (len(d), d.count(b'\x00')))
except Exception as e:
    print("FAIL:", e)
    sys.exit(1)
