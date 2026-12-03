#!/usr/bin/env python3
"""Reconstruct index.html from index.html.gz (idempotent)."""
import gzip, shutil, os

def main():
    if not os.path.exists('index.html.gz'):
        print('index.html.gz not found, nothing to do')
        return
    with open('index.html.gz', 'rb') as f, gzip.open(f, 'rb') as g:
        with open('index.html', 'wb') as out:
            shutil.copyfileobj(g, out)
    size = os.path.getsize('index.html')
    print(f'reconstructed index.html: {size} bytes')

if __name__ == '__main__':
    main()
