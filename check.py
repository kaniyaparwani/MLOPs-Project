from retail import *
import sys
raw=pd.read_excel(sys.argv[1],dtype={'StockCode':str,'InvoiceNo':str}) if len(sys.argv)>1 else pd.read_csv('demo.csv')
d,a=clean(raw)
print(a)
assert np.isclose(d.Revenue.sum(),(raw.Quantity*raw.UnitPrice).sum())
for name,fn in tools.items():
    print(name,fn(d).to_string())
