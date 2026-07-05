import psycopg2
conn = psycopg2.connect('postgresql://curator:curator@postgres:5432/papers')
cur = conn.cursor()
cur.execute("INSERT INTO papers (arxiv_id, title, authors, abstract, categories, pdf_url, parsed_text) VALUES ('test123', 'Test Paper', 'Author', 'Abstract', 'cs.AI', '', 'parsed')")
conn.commit()
print('insert OK')
cur.execute('SELECT COUNT(*) FROM papers')
print('count:', cur.fetchone())
conn.close()