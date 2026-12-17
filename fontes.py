"""Inspeciona as fontes e as medidas dos rankings sem executar consultas."""
import sys
import re
sys.path.insert(0, '.tools')
from pbixray import PBIXRay

model = PBIXRay(sys.argv[1])
for table, expression in model.power_query.itertuples(index=False, name=None):
    sources = re.findall(r'"([A-Za-z]:\\[^"]+)"', str(expression))
    print(table, sources or re.findall(r'(\w+\.\w+)\(', str(expression))[:2])
for measure in model.dax_measures.itertuples():
    if re.fullmatch(r'(ranking da|pontuação) liga (on|off)( Patos)?', measure.Name.strip(), re.I):
        print(measure.Name, measure.Expression)
