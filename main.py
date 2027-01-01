
import os,re,requests
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime
from flask import Flask,request,jsonify
app=Flask(__name__); TG=os.environ['TELEGRAM_TOKEN']; CROMA=os.environ['CROMA_API_KEY']; PLACAPI=os.environ.get('PLACAPI_API_KEY','')
API=f"https://api.telegram.org/bot{TG}"; H={"Authorization":f"Bearer {CROMA}","Content-Type":"application/json"}; state={}; busy=set()
KB={"keyboard":[[{"text":"📋 General"},{"text":"🚗 Punto"}],[{"text":"👤 Propietario"},{"text":"📏 Medidas"}],[{"text":"🚌 Público pasajeros"},{"text":"🪪 Licencia"}],[{"text":"⚖️ Procesos"},{"text":"🔎 VIN"}],[{"text":"🚜 Maquinaria"}],[{"text":"💊 INVIMA"},{"text":"❌ Cancelar"}]],"resize_keyboard":True}
def _btn(t,d): return {"text":t,"callback_data":d}
MENU_IK={"inline_keyboard":[[_btn("📋 General","general_menu"),_btn("🚗 Punto","punto")],[_btn("👤 Propietario","propietario"),_btn("📏 Medidas","medidas")],[_btn("🚌 Público pasajeros","pasajeros"),_btn("⚖️ Procesos","procesos")],[_btn("🔎 VIN","vin"),_btn("🚜 Maquinaria","maquinaria")],[_btn("⚖️ Embargos / Judicial","embargojudicial")],[_btn("💊 INVIMA","invima")],[_btn("❌ Cancelar","cancel")]]}
GENERAL_IK={"inline_keyboard":[[_btn("Documento","documento")],[_btn("Vehículo","vehiculo")],[_btn("⬅️ Atrás","menu")]]}
ATRAS_IK={"inline_keyboard":[[_btn("⬅️ Atrás","menu")]]}
def send(c,t,ik=None):
 for _ in range(3):
  try:
   requests.post(f"{API}/sendMessage",json={"chat_id":c,"text":t[:4000],"reply_markup":ik or MENU_IK},timeout=20); return
  except Exception: pass
def post(u,p):
 r=requests.post(u,headers=H,json=p,timeout=120)
 if r.status_code>=400:
  if "runt_unanswerable" in r.text: raise Exception("El RUNT devuelve error en ese registro y Croma no lo puede leer. No quiere decir que la placa no exista, y reintentarla no cambia la respuesta.")
  raise Exception(f"{r.status_code}: {r.text[:500]}")
 return r.json().get("data",{})
_cache={}
def consulta(p):
 import time
 t=_cache.get(p)
 if t and time.time()-t[0]<900: return t[1]
 try: d=post("https://api.croma.run/co/runt/vehicle-history-by-plate/v1",{"plate":p})
 except Exception: d=post("https://api.croma.run/co/runt/vehicle-history-by-plate/v1",{"plate":p,"cache":False})
 if d.get("found"): _cache[p]=(time.time(),d)
 return d
def _iso(f):
 try:
  d,m,a=str(f)[:10].split('/'); return f"{a}-{m}-{d}"
 except: return f
def _g(d,*ks):
 for k in ks:
  if isinstance(d,dict) and d.get(k) not in (None,""): return d[k]
 return None
def placapi(p):
 if not PLACAPI: raise Exception("sin_placapi")
 r=requests.post("https://placapi.com/api/consulta-placa",headers={"x-api-key":PLACAPI,"Content-Type":"application/json"},json={"placa":p},timeout=120)
 if r.status_code>=400: raise Exception(f"PlacApi {r.status_code}: {r.text[:300]}")
 d=r.json().get("data") or {}; ig=d.get("informacionGeneral") or {}; dt=d.get("datosTecnicos") or {}
 oc=d.get("tarjetaOperacion") or {}
 if isinstance(oc,list): oc=oc[0] if oc else {}
 oc=dict(oc) if isinstance(oc,dict) else {"valor":str(oc)}
 oc.setdefault("card_number",_g(oc,"nroTarjetaOperacion","numeroTarjeta","noTarjeta","numero","tarjetaOperacion"))
 oc.setdefault("affiliating_company",_g(oc,"empresa","razonSocial","nombreEmpresa","empresaAfiliadora"))
 oc.setdefault("status",_g(oc,"estado","estadoTarjeta"))
 oc.setdefault("expiry_date",_iso(_g(oc,"fechaFin","fechaVencimiento","vencimiento","fechaFinVigencia")))
 oc.setdefault("transport_modality",_g(oc,"modalidadTransporte","modalidad"))
 oc.setdefault("service_modality",_g(oc,"servicio","nivelServicio","nivelDeServicio"))
 oc.setdefault("operating_radius",_g(oc,"radioAccion","radio"))
 oc.setdefault("issue_date",_iso(_g(oc,"fechaExpedicion")))
 pols=[]
 for x in d.get("polizasResponsabilidadCivil") or []:
  if isinstance(x,dict): pols.append({"policy_type":str(_g(x,"tipoPoliza","tipo","clasePoliza","amparo") or ""),"insurer":_g(x,"aseguradora","entidadExpide","entidadQueExpide","entidad","compania","nombreAseguradora"),"status":_g(x,"estado"),"policy_number":_g(x,"numeroPoliza","nroPoliza","noPoliza","poliza"),"expiry_date":_iso(_g(x,"fechaFinVigencia","fechaFin","fechaVencimiento","vencimiento")),"_raw":x})
 return {"found":True,"_fuente":"PlacApi (respaldo, 10 créditos)","owners":[{"name":"PlacApi no entrega propietario por placa sola"}],
 "vehicle":{"brand":ig.get("marca"),"line":ig.get("linea"),"model_year":ig.get("modelo"),"vehicle_class":ig.get("claseVehiculo"),"body_type":ig.get("tipoCarroceria"),"color":ig.get("color"),"service_type":ig.get("tipoServicio"),"registration_status":ig.get("estadoDelVehiculo"),"traffic_authority":ig.get("organismoTransito"),"registration_date":_iso(ig.get("fechaMatricula")),"vin":ig.get("noVin") or d.get("vin"),"engine_number":ig.get("noMotor"),"classification":ig.get("clasificacion"),"fuel_type":ig.get("tipoCombustible"),"engine_displacement":ig.get("cilindraje"),"axle_count":ig.get("noEjes"),"gross_weight":ig.get("pesoBruto")},
 "specifications":{"length":dt.get("largo"),"width":dt.get("ancho"),"height":dt.get("alto"),"axle_count":dt.get("noEjes"),"tire_count":dt.get("noLlantas"),"gross_weight":dt.get("pesoBrutoVehicular"),"load_capacity":dt.get("capacidadCarga")},
 "soat_policies":[{"insurer":x.get("entidadExpideSoat"),"status":x.get("estado"),"expiry_date":_iso(x.get("fechaVencimiento"))} for x in (d.get("soat") or []) if isinstance(x,dict)],
 "inspections":[{"status":x.get("estado"),"expiry_date":_iso(x.get("fechaVencimiento"))} for x in (d.get("tecnoMecanica") or []) if isinstance(x,dict)],
 "operation_card":oc,"civil_liability":pols,"traffic_license":{"license_number":_g(ig,"licenciaTransito","noLicenciaTransito","numeroLicenciaTransito","tarjetaRegistro","noTarjetaRegistro","numeroTarjetaRegistro"),"license_status":_g(ig,"estadoLicencia","estadoTarjetaRegistro")},
 "ownership_limitations":d.get("limitacionPropiedad") or [],"limitation":None}

def automatica(p):
 try:
  try: c=post("https://api.croma.run/co/runt/citizen-by-plate/v1",{"plate":p})
  except Exception: c=post("https://api.croma.run/co/runt/citizen-by-plate/v1",{"plate":p,"cache":False})
 except Exception as e: raise Exception("propietario-por-placa: "+str(e)[:150])
 o=c.get("owner") or {}
 num=re.sub(r'\D','',str(o.get("document_number") or ""))
 if not num: raise Exception("sin_propietario")
 t=str(o.get("document_type") or "CC").upper(); t=next((x for x in ["NIT","CC","CE","TI","PA","PPT"] if x in t),"CC")
 try:
  return post("https://api.croma.run/co/runt/vehicle-by-plate/v1",{"plate":p,"document_type":t,"document_number":num})
 except Exception:
  vin=None
  def _bv(o):
   nonlocal vin
   if vin: return
   if isinstance(o,dict):
    for k,v in o.items():
     if "vin" in str(k).lower() and isinstance(v,str) and len(re.sub(r'[^A-Z0-9]','',v.upper()))==17: vin=re.sub(r'[^A-Z0-9]','',v.upper()); return
     _bv(v)
   elif isinstance(o,list):
    for v in o: _bv(v)
  _bv(c)
  if not vin: raise Exception("vehiculo-por-placa fallo y propietario no trae VIN")
  return post("https://api.croma.run/co/runt/vehicle-by-vin/v1",{"vin":vin})
def completa(p,d,fresco=False):
 v=d.get("vehicle") or {}; o=(d.get("owners") or v.get("owners") or [{}])[0]
 num=re.sub(r'\D','',str(o.get("document_number") or ""))
 if not num: return d
 t=str(o.get("document_type") or "CC").upper(); t=next((x for x in ["NIT","CC","CE","TI","PA","PPT"] if x in t),"CC")
 d2=post("https://api.croma.run/co/runt/vehicle-by-plate/v1",{"plate":p,"document_type":t,"document_number":num,**({"cache":False} if fresco else {})})
 d=dict(d)
 for k,val in d2.items():
  if val in (None,[],{}): continue
  if isinstance(val,dict) and isinstance(d.get(k),dict):
   m=dict(d[k]); m.update({kk:vv for kk,vv in val.items() if vv not in (None,"",[],{})}); d[k]=m
  else: d[k]=val
 return d
def fecha(f):
 if not f: return "-"
 try:
  x=datetime.strptime(str(f)[:10],"%Y-%m-%d").date(); n=(x-date.today()).days
  return f"{x.strftime('%d/%m/%Y')} {'✅ vigente' if n>=0 else '❌ vencido'} ({abs(n)} días)"
 except: return str(f)

def nombre(o):
 if not isinstance(o,dict): return "-"
 for k in ("name","full_name","owner_name","business_name","company_name","legal_name","razon_social","entity_name","nombre","nombre_completo"):
  v=o.get(k)
  if v and str(v).strip().lower() not in ("none","null","-"): return str(v).strip()
 partes=[o.get(k) for k in ("first_name","second_name","last_name","second_last_name","nombres","apellidos")]
 partes=[str(x).strip() for x in partes if x and str(x).strip().lower()!="none"]
 if partes: return " ".join(partes)
 for k in ("owner","person","company","entity","propietario","empresa"):
  v=o.get(k)
  if isinstance(v,dict):
   n=nombre(v)
   if n!="-": return n
 return "No registra nombre"

def campo(d,v,claves):
 for fuente in (v,d,d.get("traffic_license") or {},d.get("registration") or {}):
  if isinstance(fuente,dict):
   for k in claves:
    x=fuente.get(k)
    if x not in (None,"","None"): return x
 return "-"

def embargo_txt(d):
 partes=[]
 def txt_lim(x):
  if isinstance(x,dict):
   base=x.get("description") or x.get("limitation_type") or x.get("type") or x.get("guarantee_type") or "Limitación registrada"
   acre=x.get("creditor") or x.get("creditor_name") or x.get("entity")
   fecha_reg=str(x.get("registered_date") or x.get("date") or "")[:4]
   return str(base)+(f" - {acre}" if acre else "")+(f" (desde {fecha_reg})" if fecha_reg else "")
  return str(x)
 for x in d.get("ownership_limitations") or []: partes.append(txt_lim(x))
 for k in ("limitation","ownership_limitation","guarantee","movable_guarantee"):
  v=d.get(k)
  if v and str(v).lower() not in ("none","null","sin registro","no registra","{}","[]"):
   t=txt_lim(v) if isinstance(v,dict) else str(v)
   if t not in partes: partes.append(t)
 return "⚖️ Embargo/limitación: "+("; ".join(partes) if partes else "✅ Sin registro")
def es_publico(d):
 v=d.get("vehicle") or {}; s=str(v.get("service_type") or v.get("service") or "").upper()
 return any(x in s for x in ("PUBLIC","PÚBLIC","ESPECIAL")) or bool(d.get("operation_card"))
def bloque_especial(d):
 oc=d.get("operation_card") or {}; pols=d.get("civil_liability") or []
 def seg(nombre,clave):
  t=lambda x:str(x.get("policy_type") or "").upper()
  c=[x for x in pols if (clave in t(x) or "AMBAS" in t(x) or ("RCC" in t(x) and clave=="CONTRACT") or ("RCE" in t(x) and clave=="EXTRA")) and (clave=="EXTRA" or "EXTRACONTRACT" not in t(x))]
  if not c: return f"{nombre}: No registra"
  x=max(c,key=lambda y:str(y.get("expiry_date") or "")); return f"{nombre}: {x.get('insurer') or '-'} | {x.get('status') or '-'}\n  Póliza: {x.get('policy_number') or '-'} | Vence: {fecha(x.get('expiry_date'))}"
 conocidos={"card_number","affiliating_company","transport_modality","service_modality","operating_radius","issue_date","start_date","expiry_date","status","empresaAfiliadora","estado","fechaExpedicion","fechaFin","fechaInicio","modalidadTransporte","nroTarjetaOperacion","radioAccion","servicio"}
 extras="".join(f"\n{k}: {v}" for k,v in oc.items() if k not in conocidos and v not in (None,"",[],{}))
 return f"\n\n🪪 Tarjeta de operación\nEstado: {oc.get('status') or 'No registra'}\nNúmero: {oc.get('card_number') or '-'}\nEmpresa: {oc.get('affiliating_company') or '-'}\nModalidad: {oc.get('transport_modality') or '-'} | Servicio: {oc.get('service_modality') or '-'}\nRadio: {oc.get('operating_radius') or '-'}" +extras+f"\nVence: {fecha(oc.get('expiry_date'))}\n\n🛡️ Pólizas\n{seg('Contractual','CONTRACT')}\n{seg('Extracontractual','EXTRA')}"
def es_remolque(p): return bool(re.fullmatch(r'[RS][0-9]{5}',p or ""))
def rndc(p):
 r=post("https://api.croma.run/co/rndc/vehicle/v1",{"plate":p})
 if not r.get("found"): raise Exception("rndc_no_encontrado")
 return {"found":True,"_fuente":"RNDC","vehicle":{"vehicle_class":"SEMIRREMOLQUE" if p[0]=="S" else "REMOLQUE","registration_status":r.get("registration_status")},"soat_policies":[{"expiry_date":r.get("soat_expires_on")}] if r.get("soat_expires_on") else [],"inspections":[{"status":"-","expiry_date":r.get("technical_inspection_expires_on")}] if r.get("technical_inspection_expires_on") else [],"owners":[]}
def consulta_punto(p):
 try:
  d=consulta(p)
  if d.get("found"):
   if es_remolque(p):
    try: d=completa(p,d)
    except Exception: pass
    if es_remolque(p) and (not (d.get("vehicle") or {}).get("brand") or not (d.get("traffic_license") or {}).get("license_number")):
     try:
      d2=placapi(p)
      for k,val in d2.items():
       if isinstance(val,dict) and isinstance(d.get(k),dict):
        m=dict(d[k])
        for kk,vv in val.items():
         if m.get(kk) in (None,"",[],{}) and vv not in (None,"",[],{}): m[kk]=vv
        d[k]=m
       elif d.get(k) in (None,"",[],{}) and val not in (None,"",[],{}): d[k]=val
     except Exception: pass
    return d
   return d
  if not es_remolque(p): return d
  raise Exception("no_encontrado_runt")
 except Exception as e:
  if es_remolque(p):
   for fn in (automatica,placapi,rndc):
    try:
     d=fn(p)
     if d.get("found"): return d
    except Exception: pass
   return {"found":False}
  try: return automatica(p)
  except Exception as e2:
   raise Exception(str(e)+'\n\nSegunda ruta: '+str(e2)[:250])
def buscar_fth(d):
 hall=[]
 def rec(o):
  if isinstance(o,dict):
   for k,val in o.items():
    kl=str(k).lower()
    if any(x in kl for x in ("homolog","fth","ficha_tecnica","ficha tecnica","technical_sheet","approval_number","type_approval","manifiesto","manifest","declaracion_import","declaración_import","import_declaration","levante","aduana","customs")) and val not in (None,"",[],{}):
     t=f"{k}: {str(val)[:160]}"
     if t not in hall: hall.append(t)
    rec(val)
  elif isinstance(o,list):
   for val in o[:10]: rec(val)
 rec(d)
 return hall

def fmt(tipo,p,d):
 if not d.get("found"): return f"❌ No encontré la placa {p} en RUNT."
 v=d.get("vehicle") or {}; owners=d.get("owners") or v.get("owners") or []
 soat=(d.get("soat_policies") or [{}])[0]; rtm=(d.get("inspections") or [{}])[0]
 cab=f"{v.get('brand') or ''} {v.get('line') or ''} {v.get('model_year') or ''}"
 if tipo=="medidas":
  e=d.get("specifications") or {}; m=lambda x:f"{x} m" if x not in (None,"",0) else "No registra"
  fth=buscar_fth(d)
  fth_txt="\n\n🧾 Homologación / FTH / Importación:\n"+("\n".join(fth) if fth else "Croma no trae FTH ni manifiesto/declaración en esta consulta")
  return f"📏 Medidas {p}\n{cab}\nClase: {v.get('vehicle_class','-')} | Carrocería: {v.get('body_type','-')}\nLargo: {m(e.get('length'))}\nAncho: {m(e.get('width'))}\nAlto: {m(e.get('height'))}\nEjes: {e.get('axle_count') or v.get('axle_count') or 'No registra'} | Llantas: {e.get('tire_count') or 'No registra'}\nPeso bruto: {e.get('gross_weight') or v.get('gross_weight') or 'No registra'} kg\nCapacidad carga: {e.get('load_capacity') or v.get('load_capacity') or 'No registra'} kg"+fth_txt
 if tipo in ("especial","pasajeros"):
  oc=d.get("operation_card") or {}; own=(owners[0] if owners else {})
  modalidad=oc.get('transport_modality') or oc.get('service_modality') or campo(d,v,('transport_modality','service_modality','modalidad','modalidad_transporte'))
  nivel=campo(d,v,('service_level','nivel_servicio','level_of_service'))
  if nivel=="-": nivel=oc.get('service_level') or oc.get('nivel_servicio') or "-"
  capacidad=campo(d,v,('passenger_capacity','seating_capacity','capacity','capacidad_pasajeros','numero_pasajeros','seats'))
  return f"🚌 Público de pasajeros {p}\n{cab}\nClase: {v.get('vehicle_class','-')} | Carrocería: {v.get('body_type','-')}\nServicio: {campo(d,v,('service_type','service','tipo_servicio'))}\nModalidad: {modalidad}\nNivel de servicio: {nivel}\nCapacidad pasajeros: {capacidad}\nPropietario: {nombre(own)}\nIdentificación propietario: {own.get('document_type') or ''} {own.get('document_number') or '-'}\nOrganismo tránsito: {campo(d,v,('traffic_authority','transit_authority','registration_authority','organismo_transito','authority'))}\n{embargo_txt(d)}\nSOAT: {soat.get('insurer','-')} vence {fecha(soat.get('expiry_date'))}\nTecnomecánica: {rtm.get('status','-')} vence {fecha(rtm.get('expiry_date'))}"+bloque_especial(d)
 if tipo=="maquinaria":
  hall=[]
  def buscar(o,ruta=""):
   if isinstance(o,dict):
    for k,val in o.items():
     kl=str(k).lower()
     if any(x in kl for x in ("gps","guia","guide","moviliz","permiso","permit","dispositivo","device","tracking","pcr","circulacion","circulation","tarjeta","card_number","licencia_transito","transit_license","registration_card","habilitacion","unique_id","numero_unico")) and val not in (None,"",[],{}):
      hall.append(f"{k}: {str(val)[:180]}")
     buscar(val,ruta+"/"+str(k))
   elif isinstance(o,list):
    for val in o[:5]: buscar(val,ruta)
  buscar(d)
  def plano(o):
   if isinstance(o,dict): return "\n".join(f"{k}: {str(val)[:120]}" for k,val in o.items() if val not in (None,"",[],{})) or "vacío"
   return str(o)[:300] if o else "vacío"
  sp=d.get("specifications") or {}
  med=" | ".join(f"{n}: {sp[k]/1000:.2f} m" for n,k in (("Alto","height"),("Ancho","width"),("Largo","length")) if isinstance(sp.get(k),(int,float)))
  datos="\n".join(dict.fromkeys(hall)) if hall else "Croma no entrega guía, GPS ni PCR: eso solo sale en la página del RUNT con placa + documento del propietario."
  if med: datos="📏 "+med+"\n\n"+datos
  return f"🚜 Maquinaria {p}\n{cab}\nClase: {v.get('vehicle_class','-')} | Estado: {v.get('registration_status','-')}\nOrganismo tránsito: {campo(d,v,('traffic_authority','transit_authority','registration_authority','organismo_transito','authority'))}\nSerie: {campo(d,v,('vin','vin_number','chassis_number','serial_number','chassis','serial'))}\nMotor: {campo(d,v,('engine_number','motor_number','numero_motor'))}\nClasificación: {v.get('classification','-')} | Color: {v.get('color','-')}\nCombustible: {v.get('fuel_type','-')} | Cilindraje: {v.get('engine_displacement','-')} cc\nFecha de registro: {str(v.get('registration_date') or '-')[8:10]}/{str(v.get('registration_date') or '-')[5:7]}/{str(v.get('registration_date') or '-')[0:4]}\nTarjeta de registro / GPS / PCR: solo salen en la página del RUNT (placa + documento del propietario)\n{embargo_txt(d)}\n\n📡 Guía / GPS / permisos\n{datos}\n\n✅ Para movilizarla debe tener:\n1. Guía de movilización o tránsito vigente (portal RNMA del RUNT, la solicita el propietario)\n2. GPS instalado y funcionando, de proveedor habilitado\n3. Tarjeta de registro de maquinaria\n4. Si va en cama baja y supera peso o medidas: permiso de carga extradimensionada/extrapesada (INVIAS o la vía que corresponda)\n\nLa guía y la solicitud no salen en consulta pública: se verifican en el portal RNMA con el usuario del propietario."
 if tipo=="punto" and es_remolque(p):
  lic=d.get("traffic_license") or {}; own=(owners[0] if owners else {})
  clase=v.get('vehicle_class') or ("SEMIRREMOLQUE" if p[0]=="S" else "REMOLQUE")
  e=d.get("specifications") or {}
  ejes=e.get('axle_count') or v.get('axle_count') or campo(d,v,('axle_count','numero_ejes','no_ejes','ejes'))
  llantas=e.get('tire_count') or v.get('tire_count') or campo(d,v,('tire_count','numero_llantas','no_llantas','llantas'))
  med=lambda x: (f"{x/1000:.2f} m" if isinstance(x,(int,float)) and x>100 else (f"{x} m" if x not in (None,"","-") else "-"))
  alto=med(e.get('height') or v.get('height')); ancho=med(e.get('width') or v.get('width')); largo=med(e.get('length') or v.get('length'))
  numid=campo(d,v,('vin','vin_number','chassis_number','serial_number','chassis','serial','numero_identificacion'))
  fmat=str(campo(d,v,('registration_date','fecha_matricula','fecha_registro','matricula_date')) or "")
  amat=int(fmat[:4]) if fmat[:4].isdigit() else None
  plazo=("31/05/2027" if amat and amat<=2010 else "31/08/2027" if amat and amat<=2020 else "31/12/2027" if amat and amat<=2025 else "dentro de 2 años desde la matrícula" if amat else "según año de matrícula")
  rtm_txt=f"{rtm.get('status') or '-'} vence {fecha(rtm.get('expiry_date'))}" if rtm.get('expiry_date') else f"No registra (primera RTM a más tardar: {plazo})"
  return f"🚛 {p}\n{cab}\nClase: {clase}\nTipo de carrocería: {v.get('body_type') or campo(d,v,('body_type','tipo_carroceria','carroceria'))}\nCantidad de ejes: {ejes}\nCantidad de llantas: {llantas}\nNúmero de identificación: {numid}\nAlto total: {alto} | Ancho total: {ancho} | Largo total: {largo}\nEstado: {v.get('registration_status','-')}\nTarjeta de registro de {'semirremolque' if p[0]=='S' else 'remolque'}: {campo(d,v,('registration_card_number','tarjeta_registro','numero_tarjeta_registro','registration_card','card_number')) if campo(d,v,('registration_card_number','tarjeta_registro','numero_tarjeta_registro','registration_card','card_number'))!='-' else (lic.get('license_number') or '-')} ({lic.get('license_status') or '-'})\nPropietario: {nombre(own)}\nIdentificación propietario: {own.get('document_type') or ''} {own.get('document_number') or '-'}\nOrganismo tránsito: {campo(d,v,('traffic_authority','transit_authority','registration_authority','organismo_transito','authority'))}\nTecnomecánica: {rtm_txt}\n{embargo_txt(d)}"
 if tipo=="punto": return f"🚗 {p}\nMarca: {v.get('brand') or '-'}\nLínea: {v.get('line') or '-'}\nModelo: {v.get('model_year') or '-'}\nClase: {v.get('vehicle_class') or '-'}\nServicio: {campo(d,v,('service_type','service','tipo_servicio'))}\nSOAT: vence {fecha(soat.get('expiry_date'))}\nTecnomecánica: {rtm.get('status') or ''} vence {fecha(rtm.get('expiry_date'))}"
 if tipo=="propietario": return "\n".join([f"👤 Propietario {p}"]+[f"{nombre(o)} - {o.get('document_type') or ''} {o.get('document_number') or ''}" for o in owners])
 if tipo=="embargo":
  lim=d.get("ownership_limitations") or []; return f"⚖️ Limitaciones {p}\n"+("\n".join(str(x.get('description') or x.get('limitation_type') or x) for x in lim) if lim else "Sin registro")
 own=owners[0] if owners else {}
 lic=d.get("traffic_license") or {}; imp=d.get("import_record") or {}
 return f"📋 Consulta general {p}\n{cab}\nLicencia de tránsito: {lic.get('license_number') or '-'} ({lic.get('license_status') or '-'})\nFecha expedición licencia: {fecha(lic.get('enrollment_date'))}\nRegistro de importación: {imp.get('import_record_number') or '-'} {fecha(imp.get('import_record_date'))}\nClase: {v.get('vehicle_class','-')} | Color: {v.get('color','-')}\nServicio: {campo(d,v,('service_type','service','tipo_servicio'))}\nEstado: {v.get('registration_status','-')}\nOrganismo tránsito: {campo(d,v,('traffic_authority','transit_authority','registration_authority','organismo_transito','authority'))}\nFecha matrícula: {campo(d,v,('registration_date','enrollment_date','initial_registration_date','fecha_matricula'))}\nVIN/Chasis: {campo(d,v,('vin','vin_number','chassis_number','serial_number','chassis','serial'))}\nMotor: {campo(d,v,('engine_number','motor_number','numero_motor'))}\nManifiesto importación: {campo(d,v,('import_declaration_number','customs_declaration_number','manifiesto_importacion','numero_manifiesto','declaration_number','import_number','manifiesto'))}\nFecha manifiesto: {campo(d,v,('import_declaration_date','customs_declaration_date','fecha_manifiesto','declaration_date','import_date'))}\nAduana: {campo(d,v,('customs_office','customs','aduana','import_customs'))}\nPropietario: {nombre(own)}\nDocumento: {own.get('document_type') or ''} {own.get('document_number') or '-'}\nSOAT vence: {fecha(soat.get('expiry_date'))}\nTecnomecánica vence: {fecha(rtm.get('expiry_date'))}"


def pesos(x):
 try: return "$"+f"{float(x):,.0f}".replace(",",".")
 except: return "-"
def fmt_simit(d):
 if not d or not d.get("found"): return "\n\n🚨 Multas y comparendos (SIMIT)\nSin registro en SIMIT."
 sm=d.get("summary") or {}; fines=d.get("fines") or []
 out=["\n\n🚨 Multas y comparendos (SIMIT)"]
 if d.get("clear") or not fines: out.append("✅ Paz y salvo, no debe multas ni comparendos.")
 else:
  out.append(f"Pendientes: {len(fines)} | Total debe: {pesos(sm.get('total'))}")
  if sm.get("payable_total") not in (None,sm.get("total")): out.append(f"Pagable por SIMIT: {pesos(sm.get('payable_total'))}")
  for f in fines[:10]:
   tipo="Comparendo" if f.get("is_comparendo") else "Multa"
   out.append(f"\n• {tipo} {f.get('ticket_number') or '-'} | {f.get('status') or '-'}")
   out.append(f"  Fecha: {f.get('infraction_date') or '-'} | Placa: {f.get('plate') or '-'}")
   out.append(f"  Organismo: {f.get('traffic_authority') or '-'}")
   for inf in f.get("infractions") or []: out.append(f"  Infracción {inf.get('code') or ''}: {inf.get('description') or '-'}")
   out.append(f"  Valor: {pesos(f.get('amount'))} | A pagar: {pesos(f.get('amount_payable'))}")
  if len(fines)>10: out.append(f"\n... y {len(fines)-10} más")
 ac=d.get("payment_agreements") or []
 if ac: out.append(f"\nAcuerdos de pago: {len(ac)} | Total acuerdos: {pesos(sm.get('total_agreements'))}")
 return "\n".join(out)
def simit(termino):
 try: return fmt_simit(post("https://api.croma.run/co/simit/account-status/v1",{"document_number":termino}))
 except Exception as e: return "\n\n🚨 Multas y comparendos (SIMIT)\n⚠️ No se pudo consultar, intenta de nuevo."
def fmt_licencia(num,d):
 if not d.get("found"): return f"❌ No encontré la cédula {num} en RUNT."
 p=d.get("person") or {}; out=[f"🪪 Licencia de conducción",f"Nombre: {p.get('full_name') or '-'}",f"Documento: {d.get('document_type') or 'CC'} {d.get('document_number') or num}",f"Estado conductor: {p.get('driver_status') or '-'}"]
 lics=d.get("licenses") or []
 if not lics: out.append("\nNo registra licencia de conducción.")
 for lic in lics:
  out.append(f"\nLicencia: {lic.get('license_number') or '-'}")
  out.append(f"Estado: {lic.get('status') or '-'}")
  _est=str(lic.get('status') or '').upper()
  if lic.get('suspension_end_date') or 'SUSPEND' in _est:
   out.append(f"⛔ SUSPENDIDA: desde {lic.get('suspension_start_date') or '-'} hasta {lic.get('suspension_end_date') or '-'}")
   if lic.get('resolution_number'): out.append(f"Resolución suspensión: {lic.get('resolution_number')}")
  else: out.append("✅ No está suspendida")
  if lic.get('is_retained'): out.append("⚠️ Licencia RETENIDA")
  if lic.get('cancellation_date'): out.append(f"⛔ CANCELADA el {lic.get('cancellation_date')} por {lic.get('cancelling_authority') or '-'}")
  out.append(f"Organismo de tránsito: {lic.get('issuing_authority') or lic.get('traffic_authority') or '-'}")
  if lic.get('restrictions'): out.append(f"Restricciones: {lic.get('restrictions')}")
  for c in lic.get("categories") or []:
   out.append(f"• Categoría {c.get('category') or '-'}: vence {fecha(c.get('expiry_date'))}")
 f=d.get("fines") or {}
 if f: out.append(f"\nMultas: {'Tiene multas pendientes' if f.get('has_fines') else 'Paz y salvo'}")
 return "\n".join(out)

def fmt_embargo_judicial(p,d,solo=False):
 v=d.get("vehicle") or {}; owners=d.get("owners") or v.get("owners") or []; own=owners[0] if owners else {}
 out=[f"⚖️ Embargo judicial y garantías"] if solo else [f"⚖️ Embargo judicial y garantías {p}",f"{v.get('brand') or ''} {v.get('line') or ''} {v.get('model_year') or ''}",f"Propietario: {nombre(own)}",f"\n1) RUNT\n{embargo_txt(d)}"]
 _num0=re.sub(r'\D','',str(own.get("document_number") or ""))
 _t0=str(own.get("document_type") or "CC").upper(); _t0=next((x for x in ["NIT","CC","CE","TI","PA","PPT"] if x in _t0),"CC")
 _ex=ThreadPoolExecutor(2)
 _fg=_ex.submit(post,"https://api.croma.run/co/garantias-mobiliarias/pledges-by-plate/v1",{"plate":p})
 _fr=_ex.submit(post,"https://api.croma.run/co/rama-judicial/cases-by-document/v1",{"document_type":_t0,"document_number":_num0}) if _num0 else None
 try:
  g=_fg.result()
  pledges=g.get("pledges") or []
  out.append(f"\nGarantías Mobiliarias (Confecámaras)")
  if not pledges: out.append("✅ Sin garantías registradas por placa")
  for x in pledges[:5]:
   cred=", ".join(str(c.get("name")) for c in x.get("creditors") or [] if c.get("name"))
   out.append(f"• {x.get('guarantee_type') or 'Garantía'} | Acreedor: {cred or '-'}")
   out.append(f"  Monto máximo: {pesos(x.get('max_secured_amount'))} | Folio: {x.get('registration_number') or '-'}")
   out.append(f"  Registrada: {str(x.get('registered_at') or '-')[:10]} | Finaliza: {x.get('end_date') or '-'}")
 except Exception as e: out.append(f"\nGarantías Mobiliarias\n⚠️ No se pudo consultar: {str(e)[:150]}")
 num=re.sub(r'\D','',str(own.get("document_number") or ""))
 out.append("\nRama Judicial (procesos del propietario)")
 if not num: out.append("⚠️ Sin documento del propietario pa' buscar procesos")
 else:
  try:
   r=_fr.result()
   cases=r.get("cases") or []
   ejec=[c for c in cases if "EJECUT" in str(c.get("case_class") or "").upper()]
   out.append(f"Procesos encontrados: {len(cases)} | Ejecutivos: {len(ejec)}")
   if ejec: out.append("⚠️ Son del propietario, no confirman embargo de esta placa. Primeros 3:")
   for c in ejec[:3]:
    out.append(f"• {c.get('case_class') or 'Ejecutivo'}")
    out.append(f"  Juzgado: {c.get('court') or '-'} ({c.get('city') or '-'})")
    out.append(f"  Radicado: {c.get('registration_number') or '-'}")
   if not ejec: out.append("✅ Sin procesos ejecutivos públicos del propietario")
  except Exception as e: out.append(f"⚠️ No se pudo consultar: {str(e)[:150]}")
 out.append("\n⚠️ Esto es con bases públicas. Una orden de aprehensión por embargo de banco o juzgado, si no está registrada en RUNT, puede no salir aquí.")
 return "\n".join(out)

def enviar_resultado(chat,tipo,placa,d):
 if tipo=="embargojudicial": send(chat,fmt_embargo_judicial(placa,d)+"\n\n✍️ Escribe otra placa o toca otra opción del menú.")
 else: send(chat,fmt(tipo,placa,d)+(simit(placa) if tipo=="general" else "")+"\n\n✍️ Escribe otra placa o toca otra opción del menú.")

def post_live(u,p):
 import time
 d=post(u,p)
 for _ in range(24):
  su=d.get("status_url") or d.get("statusUrl") if isinstance(d,dict) else None
  if not su: return d
  time.sleep(5)
  r=requests.get(su if su.startswith("http") else "https://api.croma.run"+su,headers=H,timeout=60)
  if r.status_code>=400: raise Exception(f"{r.status_code}: {r.text[:300]}")
  j=r.json(); d=j.get("data",j)
  if isinstance(d,dict) and d.get("status") in ("completed","done","succeeded") and isinstance(d.get("result"),dict): return d["result"]
 return d
def fmt_invima(q,d):
 res=(d or {}).get("results") or []
 if not res: return f"❌ INVIMA: no encontré registros para {q}"
 out=[f"💊 INVIMA: {len(res)} resultado(s) para {q}"]
 for r in res[:5]:
  parties="; ".join(str(p.get("name") or p) if isinstance(p,dict) else str(p) for p in (r.get("parties") or [])[:4])
  out.append(f"\n📌 {r.get('product') or '-'}\nRegistro: {r.get('registration_number') or '-'} | Expediente: {r.get('id') or '-'}\nEstado: {r.get('status') or '-'} | Vence: {fecha(r.get('expires_at'))}\nGrupo: {r.get('product_group') or '-'} | Modalidad: {r.get('modality') or '-'}\nTitular: {r.get('holder') or '-'}" + (f"\nFabricante/importador: {parties}" if parties else ""))
 return "\n".join(out)
def fmt_procesos(tipo_doc,num):
 r=post("https://api.croma.run/co/rama-judicial/cases-by-document/v1",{"document_type":tipo_doc,"document_number":num})
 cases=r.get("cases") or []
 out=[f"⚖️ Procesos {tipo_doc} {num}",f"Total encontrados: {len(cases)}"]
 if not cases:
  out.append("✅ Sin procesos públicos en Rama Judicial con ese documento")
 else:
  from collections import Counter
  cnt=Counter(str(c.get("case_class") or "Sin clase") for c in cases)
  out.append("\nPor tipo:")
  for k,v in cnt.most_common(8): out.append(f"• {k}: {v}")
  ejec=[c for c in cases if "EJECUT" in str(c.get("case_class") or "").upper()]
  resto=[c for c in cases if c not in ejec]
  out.append(f"\nDetalle (ejecutivos primero, máx. 8):")
  for c in (ejec+resto)[:8]:
   out.append(f"• {c.get('case_class') or 'Proceso'}")
   out.append(f"  Juzgado: {c.get('court') or '-'} ({c.get('city') or '-'})")
   out.append(f"  Radicado: {c.get('registration_number') or '-'}")
 out.append("\n⚠️ Esto muestra procesos públicos. Una orden judicial de aprehensión/captura no es pública y puede no salir aquí.")
 return "\n".join(out)


def desglose_vin(vin):
 vin=re.sub(r'[^A-Z0-9]','',str(vin).upper())
 if len(vin)!=17: return f"\n🧩 Desglose VIN\nEse VIN tiene {len(vin)} caracteres. El desglose completo solo aplica al VIN moderno de 17."
 pais2={"9F":"Colombia","9G":"Colombia","9H":"Colombia","9B":"Brasil","93":"Brasil","94":"Brasil","95":"Brasil","96":"Brasil","97":"Brasil","98":"Brasil","99":"Brasil","8A":"Argentina","8B":"Argentina","8C":"Argentina","8D":"Argentina","8E":"Argentina","8F":"Chile","8G":"Chile","8H":"Chile","8J":"Chile","8L":"Ecuador","8M":"Ecuador","8N":"Ecuador","8P":"Ecuador","8R":"Ecuador","8X":"Venezuela","8Y":"Venezuela","8Z":"Venezuela","82":"Venezuela"}
 region={"1":"Norteamérica","2":"Norteamérica","3":"Norteamérica","4":"Norteamérica","5":"Norteamérica","6":"Oceanía","7":"Oceanía","8":"Suramérica","9":"Suramérica","A":"África","B":"África","C":"África","D":"África","E":"África","F":"África","G":"África","H":"África","J":"Asia","K":"Asia","L":"Asia","M":"Asia","N":"Asia","P":"Asia","R":"Asia","S":"Europa","T":"Europa","U":"Europa","V":"Europa","W":"Europa","X":"Europa","Y":"Europa","Z":"Europa"}
 pais={"1":"Estados Unidos","4":"Estados Unidos","5":"Estados Unidos","2":"Canadá","3":"México","6":"Australia","7":"Nueva Zelanda","8":"Argentina/Chile/Ecuador/Perú/Venezuela","9":"Brasil/Colombia/Paraguay/Uruguay","J":"Japón","K":"Corea del Sur","L":"China","M":"India/Tailandia","S":"Reino Unido/Alemania/Polonia","T":"Suiza/Chequia/Hungría/Portugal","V":"Francia/España","W":"Alemania","X":"Rusia","Y":"Suecia/Finlandia/Bélgica","Z":"Italia"}
 marcas={"1HG":"Honda","1FA":"Ford","1FT":"Ford","1G1":"Chevrolet","1GC":"Chevrolet","1GT":"GMC","2HG":"Honda","3FA":"Ford","3VW":"Volkswagen","8AP":"Peugeot","8AT":"Toyota","8AW":"Volkswagen","8LG":"Chevrolet","93H":"Honda","93Y":"Renault","9BD":"Fiat","9FA":"Mazda Colombia","9FM":"Honda Colombia","9FJ":"Chevrolet Colombia","9GC":"Chevrolet Colombia","9BG":"Chevrolet","9BW":"Volkswagen","JHM":"Honda","JT1":"Toyota","JTD":"Toyota","JTE":"Toyota","KMH":"Hyundai","KNA":"Kia","KNC":"Kia","MAL":"Hyundai","MHF":"Toyota","MMB":"Mitsubishi","MR0":"Toyota","VF1":"Renault","VF3":"Peugeot","VF7":"Citroën","VSS":"SEAT","WBA":"BMW","WBS":"BMW","WDB":"Mercedes-Benz","WDC":"Mercedes-Benz","WDD":"Mercedes-Benz","WP0":"Porsche","WVW":"Volkswagen","WV1":"Volkswagen","WV2":"Volkswagen","XTA":"Lada","YS2":"Scania","YV1":"Volvo","ZFA":"Fiat"}
 anios={"A":"1980 o 2010","B":"1981 o 2011","C":"1982 o 2012","D":"1983 o 2013","E":"1984 o 2014","F":"1985 o 2015","G":"1986 o 2016","H":"1987 o 2017","J":"1988 o 2018","K":"1989 o 2019","L":"1990 o 2020","M":"1991 o 2021","N":"1992 o 2022","P":"1993 o 2023","R":"1994 o 2024","S":"1995 o 2025","T":"1996 o 2026","V":"1997 o 2027","W":"1998 o 2028","X":"1999 o 2029","Y":"2000 o 2030","1":"2001 o 2031","2":"2002","3":"2003","4":"2004","5":"2005","6":"2006","7":"2007","8":"2008","9":"2009"}
 vals={c:i for i,c in enumerate("0123456789")}
 for c,v in zip("ABCDEFGHJKLMNPRSTUVWXYZ",[1,2,3,4,5,6,7,8,1,2,3,4,5,7,9,2,3,4,5,6,7,8,9]): vals[c]=v
 pesos=[8,7,6,5,4,3,2,10,0,9,8,7,6,5,4,3,2]
 resto=sum(vals.get(c,0)*p for c,p in zip(vin,pesos))%11
 digito="X" if resto==10 else str(resto)
 ok="✅ coincide" if digito==vin[8] else f"⚠️ no coincide, debería ser {digito} (en algunos países no se usa)"
 return ("\n🧩 Desglose del VIN"
 +f"\n1-3 Fabricante (WMI): {vin[:3]}"+(f" - {marcas[vin[:3]]}" if vin[:3] in marcas else "")
 +f"\nPaís de fabricación: {pais2.get(vin[:2],pais.get(vin[0],'No identificado'))}"
 +f"\nRegión: {region.get(vin[0],'No identificada')}"
 +f"\n4-8 Atributos del vehículo: {vin[3:8]}"
 +f"\n9 Dígito de control: {vin[8]} - {ok}"
 +f"\n10 Año: {vin[9]} - {anios.get(vin[9],'No identificado')}"
 +f"\n11 Planta de ensamble: {vin[10]}"
 +f"\n12-17 Número de serie: {vin[11:]}"
 +f"\nSquish VIN: {vin[:8]}{vin[9:11]}")
def fmt_vin(vin,d):
 if not d.get("found"): return f"❌ No encontré ese VIN en RUNT:\n{vin}\n\nRevisa que esté completo y sin errores. En vehículos viejos a veces el VIN sale con asteriscos y no se puede buscar así."
 v=d.get("vehicle") or {}
 soat=(d.get("soat_policies") or [{}])[0]; rtm=(d.get("inspections") or [{}])[0]
 def si(x): return "⚠️ Sí" if x else "No"
 out=[f"🔎 VIN {vin}",f"Placa registrada: {d.get('plate') or v.get('plate') or '-'}",
 f"{v.get('brand') or ''} {v.get('line') or ''} {v.get('model_year') or ''}",
 f"Clase: {v.get('vehicle_class') or '-'} | Carrocería: {v.get('body_type') or '-'}",
 f"Color: {v.get('color') or '-'} | Servicio: {v.get('service_type') or '-'}",
 f"Estado: {v.get('registration_status') or '-'}",
 f"\nVIN: {v.get('vin') or '-'}",
 f"Motor: {v.get('engine_number') or '-'}",
 f"Chasis: {v.get('chassis_number') or '-'}",
 f"Serie: {v.get('serial_number') or '-'}",
 f"\nRegrabado VIN: {si(v.get('vin_restamped'))} | Motor: {si(v.get('engine_restamped'))}",
 f"Regrabado chasis: {si(v.get('chassis_restamped'))} | Serie: {si(v.get('serial_restamped'))}",
 f"\nOrganismo de tránsito: {v.get('traffic_authority') or '-'}",
 f"Fecha matrícula: {str(v.get('registration_date') or '-')[:10]}",
 f"Licencia de tránsito N°: {v.get('traffic_license_number') or '-'}",
 f"\nSOAT vence: {fecha(soat.get('expiry_date'))}",
 f"Tecnomecánica vence: {fecha(rtm.get('expiry_date'))}",
 f"\nGravámenes: {si(v.get('has_liens'))} | Prendas: {si(v.get('has_pledges'))}"]
 out.append(desglose_vin(v.get("vin") or vin))
 return "\n".join(out)

def vin_de_foto(file_id):
 key=os.environ.get("OCR_API_KEY")
 if not key: raise Exception("sin_ocr")
 r=requests.post(f"{API}/getFile",json={"file_id":file_id},timeout=20); path=r.json()["result"]["file_path"]
 img=requests.get(f"https://api.telegram.org/file/bot{TG}/{path}",timeout=60).content
 def ocr_texto(b):
  try:
   r=requests.post("https://api.ocr.space/parse/image",data={"apikey":key,"OCREngine":"2","scale":"true","isTable":"true"},files={"file":("foto.jpg",b,"image/jpeg")},timeout=120)
   return "".join((x.get("ParsedText") or "")+"\n" for x in r.json().get("ParsedResults") or [])
  except Exception: return ""
 imagenes=[img]
 try:
  import io
  from PIL import Image,ImageEnhance
  base=Image.open(io.BytesIO(img)).convert("RGB"); w,h=base.size
  # zoom: recorte central y recorte superior, ampliados 3x
  for box in [(0.08,0.12,0.92,0.88),(0.15,0.0,0.95,0.60)]:
   c=base.crop((int(w*box[0]),int(h*box[1]),int(w*box[2]),int(h*box[3])))
   esc=min(3,2400/max(c.width,1))
   if esc>1: c=c.resize((int(c.width*esc),int(c.height*esc)),Image.LANCZOS)
   c=ImageEnhance.Sharpness(ImageEnhance.Contrast(c).enhance(1.5)).enhance(2.0)
   buf=io.BytesIO(); c.save(buf,format="JPEG",quality=95); imagenes.append(buf.getvalue())
 except Exception: pass
 with ThreadPoolExecutor(max_workers=3) as ex: texto="\n".join(ex.map(ocr_texto,imagenes))
 def norm(t): return re.sub(r'[^A-Z0-9]','',t.upper()).replace("I","1").replace("O","0").replace("Q","0")
 def digito_ok(vin):
  vals={c:i for i,c in enumerate("0123456789")}
  for c,v in zip("ABCDEFGHJKLMNPRSTUVWXYZ",[1,2,3,4,5,6,7,8,1,2,3,4,5,7,9,2,3,4,5,6,7,8,9]): vals[c]=v
  pesos=[8,7,6,5,4,3,2,10,0,9,8,7,6,5,4,3,2]
  resto=sum(vals.get(c,0)*p for c,p in zip(vin,pesos))%11
  return ("X" if resto==10 else str(resto))==vin[8]
 tokens=[norm(t) for t in re.split(r'[^A-Za-z0-9]+',texto)]
 tokens=[t for t in tokens if t]
 from collections import Counter
 rep=Counter(tokens)
 candidatos={}
 def add(cand,puntos):
  if len(cand)!=17 or not any(c.isalpha() for c in cand) or not any(c.isdigit() for c in cand): return
  if cand in ("DIESEL2230V1NLGDKJ",): return
  p=puntos
  if digito_ok(cand): p+=5
  if cand[-6:].isdigit(): p+=4
  if rep.get(cand,0)>1: p+=8
  candidatos[cand]=max(candidatos.get(cand,-99),p)
 for t in tokens:
  if len(t)==17: add(t,20)
  elif len(t)>17:
   for i in range(len(t)-16): add(t[i:i+17],6)
 # tokens pegados solo si uno es etiqueta VIN/CHASIS: tomar el siguiente token de 17
 for i,t in enumerate(tokens[:-1]):
  if t in ("V1N","VIN","CHAS1S","CHASIS") and len(tokens[i+1])>=17: add(tokens[i+1][:17],25)
 # placa colombiana en la misma foto
 crudos=[re.sub(r'[^A-Z0-9]','',t.upper()) for t in re.split(r'[^A-Za-z0-9]+',texto)]
 crudos=[t for t in crudos if t]
 def placa_ok(t):
  if len(t)!=6: return None
  letras=t[:3].translate(str.maketrans("0158","OISB")); nums=t[3:].translate(str.maketrans("OIQSBZ","011582"))
  if re.fullmatch(r'[A-Z]{3}[0-9]{3}',letras+nums): return letras+nums
  moto=t[:3].translate(str.maketrans("0158","OISB"))+t[3:5].translate(str.maketrans("OIQSBZ","011582"))+t[5].translate(str.maketrans("0158","OISB"))
  if re.fullmatch(r'[A-Z]{3}[0-9]{2}[A-Z]',moto): return moto
  return None
 placas=[]
 for i,t in enumerate(crudos):
  p=placa_ok(t)
  if p and p not in placas: placas.append(p)
  if i+1<len(crudos):
   p=placa_ok(t+crudos[i+1])
   if p and p not in placas: placas.append(p)
 placa=placas[0] if placas else None
 if not candidatos: return None,False,placa,placas
 vin=max(candidatos,key=candidatos.get)
 return vin, digito_ok(vin) and candidatos[vin]>=20, placa,placas

MENU="👋 ConsultasV6\nSelecciona el tipo de consulta:"
@app.get("/")
def home(): return "ConsultasV6 bot activo"

@app.get("/ping")
def ping(): return "ok v12"
@app.get("/activar")
def activar():
 try:
  r=requests.post(f"{API}/setWebhook",json={"url":os.environ.get("RENDER_EXTERNAL_URL","https://consultas-vehiculos-bot.onrender.com")+"/webhook","drop_pending_updates":True},timeout=20)
  return "Webhook activado ✅" if r.ok and r.json().get("ok") else f"Error activando webhook: {r.status_code}"
 except Exception as e: return f"Error activando webhook: {type(e).__name__}"
@app.post("/webhook")
def webhook():
 u=request.get_json(force=True)
 cb=u.get("callback_query")
 if cb:
  chat=((cb.get("message") or {}).get("chat") or {}).get("id"); data=cb.get("data") or ""
  try: requests.post(f"{API}/answerCallbackQuery",json={"callback_query_id":cb.get("id")},timeout=10)
  except Exception: pass
  if not chat: return jsonify(ok=True)
  if data=="menu": state.pop(chat,None); send(chat,MENU); return jsonify(ok=True)
  if data=="cancel": state.pop(chat,None); send(chat,"❌ Operación cancelada.\n\n"+MENU); return jsonify(ok=True)
  if data=="general_menu": send(chat,"Selecciona el Tipo de Consulta:",GENERAL_IK); return jsonify(ok=True)
  if data=="documento": state[chat]="licencia"; send(chat,"Escribe la cédula. Ej: CC 12345678",ATRAS_IK); return jsonify(ok=True)
  if data=="vehiculo": state[chat]="general"; send(chat,"Escribe la placa. Ej: ABC123",ATRAS_IK); return jsonify(ok=True)
  if data=="vin": state[chat]="vin"; send(chat,"Escribe el VIN completo, sin espacios.\nEj: 9BWZZZ377VT004251",ATRAS_IK); return jsonify(ok=True)
  if data=="procesos": state[chat]="procesos"; send(chat,"Escribe el documento así:\nCC 12345678\no\nNIT 900123456",ATRAS_IK); return jsonify(ok=True)
  if data=="invima": state[chat]="invima"; send(chat,"💊 Escribe el número de registro INVIMA o el nombre del producto.\nEj: INVIMA 2020M-0019848\no: acetaminofen",ATRAS_IK); return jsonify(ok=True)
  if data in ("punto","propietario","medidas","especial","pasajeros","maquinaria","embargojudicial"): state[chat]=data; send(chat,"Escribe la placa del vehículo de pasajeros (especial o carretera). Ej: ABC123" if data in ("especial","pasajeros") else "Escribe la placa. Ej: ABC123",ATRAS_IK); return jsonify(ok=True)
  return jsonify(ok=True)
 m=u.get("message") or {}; chat=(m.get("chat") or {}).get("id"); text=(m.get("text") or "").strip()
 if not chat: return jsonify(ok=True)
 cmd=text.split()[0].lower().split("@")[0] if text else ""
 if m.get("photo"):
  if chat in busy: send(chat,"⏳ Espera, todavía estoy revisando la consulta anterior..."); return jsonify(ok=True)
  busy.add(chat); send(chat,"📷 Leyendo la foto...")
  try:
   vin,seguro,placa,placas=vin_de_foto(m["photo"][-1]["file_id"])
   caption=(m.get("caption") or "").lower()
   quiere_placa=any(x in caption for x in ("punto","placa")) or state.get(chat)=="punto"
   # si el zoom y la foto completa difieren solo en O/Q, que elija el usuario
   variantes=[]
   if placa and any(c in "OQ" for c in placa[:3]):
    variantes=[placa]
    for i,c in enumerate(placa[:3]):
     if c in "OQ":
      v=placa[:i]+("Q" if c=="O" else "O")+placa[i+1:]
      if v not in variantes: variantes.append(v)
   if variantes and (quiere_placa or not vin):
    state[chat]=("opciones","punto",variantes); send(chat,"⚠️ Ojo, la placa trae O/Q y se confunden en foto. ¿Cuál es?\n"+"\n".join(f"{i+1}️⃣ {v}" for i,v in enumerate(variantes))+"\n\nResponde solo el número, 1 o 2.")
   elif placa and (quiere_placa or not vin):
    state.pop(chat,None); send(chat,f"✅ Placa leída: {placa}\n🚗 Consulta de Punto...")
    enviar_resultado(chat,"punto",placa,consulta_punto(placa))
   elif not vin: send(chat,"❌ No pude leer ni placa ni VIN de 17 caracteres en esa foto. Mándala más cerca, derecha y sin reflejo.")
   elif not seguro: send(chat,f"⚠️ Leí este posible VIN, pero el dígito de control no coincide:\n{vin}\n\nRevísalo y si está bien, pégalo en 🔎 VIN. Si no, manda la foto más clara.")
   else:
    send(chat,f"✅ VIN leído: {vin}\n🔎 Consultando en RUNT...")
    send(chat,fmt_vin(vin,post("https://api.croma.run/co/runt/vehicle-by-vin/v1",{"vin":vin})))
  except Exception as e:
   send(chat,"⚠️ Falta activar el OCR: agrega OCR_API_KEY en Render." if "sin_ocr" in str(e) else "⚠️ No pude leer la foto. Intenta con una más clara.")
  busy.discard(chat); return jsonify(ok=True)
 if chat in busy and cmd not in ("/cancel","❌"):
  send(chat,"⏳ Espera, todavía estoy revisando la consulta anterior..."); return jsonify(ok=True)
 tipos={"/general":"general","/punto":"punto","/embargo":"embargojudicial","/propietario":"propietario","/medidas":"medidas","/especial":"pasajeros","/pasajeros":"pasajeros","/licencia":"licencia","/maquinaria":"maquinaria","📋":"general","🚗":"punto","⚖️":"embargo","👤":"propietario","📏":"medidas","🚌":"pasajeros","🪪":"licencia","🚜":"maquinaria"}
 if cmd in ("/start","/help","/funciones"): send(chat,MENU); return jsonify(ok=True)
 if cmd in ("/cancel","❌"): state.pop(chat,None); send(chat,"❌ Operación cancelada.\n\n"+MENU); return jsonify(ok=True)
 if cmd in ("/vin","🔎"):
  state[chat]="vin"; send(chat,"Escribe el VIN completo, sin espacios.\nEj: 9BWZZZ377VT004251"); return jsonify(ok=True)
 if cmd in ("/procesos","⚖️"):
  state[chat]="procesos"; send(chat,"Escribe el documento así:\nCC 12345678\no\nNIT 900123456"); return jsonify(ok=True)
 if cmd in ("/invima","💊"):
  state[chat]="invima"; send(chat,"💊 Escribe el número de registro INVIMA o el nombre del producto.\nEj: INVIMA 2020M-0019848\no: acetaminofen"); return jsonify(ok=True)
 if cmd in ("/general","📋"):
  send(chat,"Selecciona el Tipo de Consulta:",GENERAL_IK); return jsonify(ok=True)
 if cmd in tipos:
  parts=text.split()
  if len(parts)>1 and cmd.startswith("/"): state[chat]=tipos[cmd]; text=parts[1]
  else: state[chat]=tipos[cmd]; send(chat,"Escribe la cédula. Ej: CC 12345678" if tipos[cmd]=="licencia" else ("Escribe la placa. Ej: ABC123\nRemolque: R12345 | Semirremolque: S12345" if tipos[cmd]=="punto" else "Escribe la placa. Ej: ABC123")); return jsonify(ok=True)
 if chat in state and isinstance(state[chat],tuple) and state[chat][0]=="opciones":
  variantes=state[chat][2]; t=text.strip()
  placa=variantes[int(t)-1] if t.isdigit() and 1<=int(t)<=len(variantes) else re.sub(r'[^A-Z0-9]','',t.upper())
  if placa not in variantes: send(chat,"Responde solo 1 o 2."); return jsonify(ok=True)
  state[chat]="punto"; busy.add(chat); send(chat,f"✅ Placa elegida: {placa}\n🚗 Consulta de Punto...")
  try: enviar_resultado(chat,"punto",placa,consulta_punto(placa))
  except Exception as e: send(chat,"⚠️ Error consultando. Intenta de nuevo en un momento.")
  busy.discard(chat); return jsonify(ok=True)
 if chat in state and isinstance(state[chat],tuple):
  _,tipo,placa=state[chat]
  mm=re.search(r'(NIT|CC|CE|TI|PA|PPT)\s*[:#-]?\s*([0-9][0-9.\-]*)',text.upper())
  if not mm: send(chat,"Escribe el documento así:\nNIT 900123456\no\nCC 12345678"); return jsonify(ok=True)
  num=mm.group(2).split('-')[0].replace('.','')
  state[chat]=tipo; busy.add(chat); send(chat,f"🔎 Consultando {placa} con documento...")
  try:
   d=post("https://api.croma.run/co/runt/vehicle-by-plate/v1",{"plate":placa,"document_type":mm.group(1),"document_number":num})
   enviar_resultado(chat,tipo,placa,d)
  except Exception as e: send(chat,"⚠️ Error consultando Croma.\n"+str(e)[:300])
  busy.discard(chat); return jsonify(ok=True)
 if chat in state and state[chat]=="vin":
  vin=re.sub(r'[^A-Z0-9]','',text.upper())
  vin_corregido=vin.replace("I","1").replace("O","0").replace("Q","0")
  if vin_corregido!=vin: send(chat,f"⚠️ Corregí el VIN (I=1, O/Q=0):\n{vin}\n→ {vin_corregido}")
  vin=vin_corregido
  if not (5<=len(vin)<=25): send(chat,"Ese VIN se ve incompleto. Escríbelo completo, sin espacios."); return jsonify(ok=True)
  busy.add(chat); send(chat,"🔎 Consultando VIN en RUNT...")
  try: send(chat,fmt_vin(vin,post("https://api.croma.run/co/runt/vehicle-by-vin/v1",{"vin":vin})))
  except Exception as e: send(chat,"⚠️ Error consultando Croma.\n"+str(e)[:300])
  busy.discard(chat); return jsonify(ok=True)
 if chat in state and state[chat]=="procesos":
  mm=re.search(r'(NIT|CC|CE|TI|PA|PPT)?\s*[:#-]?(\d[\d.\-]{4,})',text.upper())
  if not mm: send(chat,"Escribe el documento así:\nCC 12345678\no\nNIT 900123456"); return jsonify(ok=True)
  num=mm.group(2).split('-')[0].replace('.','')
  busy.add(chat); send(chat,"🔎 Consultando procesos...")
  try: send(chat,fmt_procesos(mm.group(1) or "CC",num)+"\n\n✍️ Escribe otro documento o toca otra opción del menú.")
  except Exception as e: send(chat,"⚠️ Error consultando Croma.\n"+str(e)[:300])
  busy.discard(chat); return jsonify(ok=True)
 if chat in state and state[chat]=="invima":
  q=text.strip()
  if len(q)<3: send(chat,"Escribe el registro o el producto. Ej: INVIMA 2020M-0019848"); return jsonify(ok=True)
  payload={"per_page":5}
  if re.search(r'INVIMA|NSO|RSA|PSA|\d{4}[A-Z]-|^[A-Z]{2,}\d',q.upper()): payload["registration_number"]=q
  else: payload["query"]=q
  busy.add(chat); send(chat,"🔎 Consultando INVIMA...")
  try: send(chat,fmt_invima(q,post("https://api.croma.run/co/invima/registrations-search/v1",payload))+"\n\n✍️ Escribe otro registro o producto, o toca otra opción.")
  except Exception as e: send(chat,f"⚠️ Error consultando INVIMA: {str(e)[:250]}")
  busy.discard(chat); return jsonify(ok=True)
 if chat in state and state[chat]=="licencia":
  num=re.sub(r'\D','',text)
  if not (5<=len(num)<=12): send(chat,"Escribe la cédula así:\nCC 12345678"); return jsonify(ok=True)
  busy.add(chat); send(chat,"🔎 Consultando licencia...")
  try:
   d=post("https://api.croma.run/co/runt/citizen-by-document/v1",{"document_number":num})
   send(chat,fmt_licencia(num,d)+simit(num)+"\n\n✍️ Escribe otra cédula o toca otra opción del menú.")
  except Exception as e: send(chat,"⚠️ Error consultando Croma.\n"+str(e)[:300])
  busy.discard(chat); return jsonify(ok=True)
 if chat in state:
  placa=re.sub(r'[^A-Z0-9]','',text.upper())
  if not re.fullmatch(r'[A-Z]{3}[0-9]{2}[A-Z0-9]|[RS][0-9]{5}|[0-9]{3}[A-Z]{3}|(MC|MA|MI)[0-9]{6}',placa): send(chat,"Placa no válida. Ej: ABC123" + ("\nRemolque: R12345 | Semirremolque: S12345" if state[chat]=="punto" else "")); return jsonify(ok=True)
  tipo=state[chat]
  if es_remolque(placa) and tipo!="punto": send(chat,"🚛 Las placas de remolque y semirremolque solo se consultan en 📍 Punto.\nToca 📍 Punto y escribe la placa otra vez."); return jsonify(ok=True)
  busy.add(chat); send(chat,f"🔎 Consultando {placa}...")
  try:
   d=consulta_punto(placa) if tipo=="punto" else consulta(placa)
   if tipo in ("medidas","especial","pasajeros","maquinaria","general"): d=completa(placa,d)
   if tipo in ("general","propietario"):
    _o=((d.get("owners") or (d.get("vehicle") or {}).get("owners") or [{}])[0])
    if nombre(_o)=="No registra nombre":
     try:
      _num=re.sub(r'\D','',str(_o.get("document_number") or ""))
      if "NIT" in str(_o.get("document_type") or "").upper():
       _r=post("https://api.croma.run/co/rues/entity-by-nit/v1",{"document_number":_num})
       _n=(_r.get("entity") or {}).get("name")
      else:
       _r=post("https://api.croma.run/co/runt/citizen-by-document/v1",{"document_number":_num})
       _n=(_r.get("person") or {}).get("full_name")
      if _n:
       if not d.get("owners"): d["owners"]=[dict(_o)]
       d["owners"][0]=dict(d["owners"][0]); d["owners"][0]["name"]=_n
     except Exception: pass
   enviar_resultado(chat,tipo,placa,d)
  except Exception as e:
   if "no lo puede leer" in str(e):
    state[chat]=("doc",tipo,placa); send(chat,f"⚠️ Croma no puede leer el registro de {placa} (pasa con muchos de servicio público de pasajeros).\n\nSi sabes el documento del propietario, escríbelo así:\nNIT 900123456\no\nCC 12345678\n\nSi no lo sabes, toca ❌ Cancelar")
   else:
    try:
     d=automatica(placa); send(chat,fmt(tipo,placa,d))
    except Exception as e2: send(chat,"⚠️ Error consultando Croma.\n"+str(e)[:200]+"\n\nSegunda ruta: "+str(e2)[:200])
  busy.discard(chat)
 else: send(chat,"⚠️ No he entendido ese mensaje.\n\n"+MENU)
 return jsonify(ok=True)
if __name__=="__main__": app.run(host="0.0.0.0",port=int(os.environ.get("PORT",10000)))