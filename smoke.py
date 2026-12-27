from streamlit.testing.v1 import AppTest
a=AppTest.from_file('app.py',default_timeout=90).run()
assert not a.exception
next(c for c in a.checkbox if c.label=='Use demo data').check().run()
a.text_input[0].set_value('products countries monthly forecast segments anomalies summary').run()
a.button[0].click().run()
print(len(a.dataframe),[j.value for j in a.json])
assert not a.exception and len(a.dataframe)>=10
print('UI and local routing OK')
