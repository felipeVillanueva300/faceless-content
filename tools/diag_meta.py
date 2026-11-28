"""Diagnóstico de acceso a Meta (temporal). No imprime el token; IDs enmascarados."""
import os, requests
T = os.environ["META_ACCESS_TOKEN"]; IG = os.environ.get("IG_USER_ID", ""); PG = os.environ.get("FB_PAGE_ID", "")
B = "https://graph.facebook.com/v23.0"
m = lambda x: ("…" + str(x)[-4:]) if x else "(vacío)"
def g(path, **p):
    p["access_token"] = T
    r = requests.get(f"{B}/{path}", params=p, timeout=30)
    j = r.json()
    if "error" in j:
        e = j["error"]; return None, f"ERROR code={e.get('code')} sub={e.get('error_subcode')} {e.get('type')}: {e.get('message','')[:160]}"
    return j, None
j, e = g("debug_token", input_token=T)
if j:
    d = j.get("data", {})
    print("Token: tipo=", d.get("type"), "| válido=", d.get("is_valid"), "| expira=", d.get("expires_at"), "| app=", d.get("application"))
    print("Permisos:", ", ".join(sorted(d.get("scopes", []))))
    for gs in d.get("granular_scopes", []):
        print("  ", gs.get("scope"), "→ objetos:", [m(t) for t in gs.get("target_ids", [])] or "todos")
    if d.get("error"): print("debug error:", d["error"])
else: print("debug_token:", e)
j, e = g("me", fields="id,name"); print("me:", (j.get("name"), m(j.get("id"))) if j else e)
print("IG_USER_ID secret:", m(IG), "| FB_PAGE_ID secret:", m(PG))
j, e = g(PG, fields="name,instagram_business_account{id,username},connected_instagram_account{id,username}")
if j:
    iba = j.get("instagram_business_account") or {}; cia = j.get("connected_instagram_account") or {}
    print("Página:", j.get("name"))
    print("  IG business vinculada:", iba.get("username"), m(iba.get("id")), "| coincide con secret:", iba.get("id") == IG)
    print("  IG connected:", cia.get("username"), m(cia.get("id")))
else: print("Página:", e)
j, e = g(IG, fields="username,name"); print("IG (secret):", (j.get("username"), j.get("name")) if j else e)
j, e = g(f"{IG}/content_publishing_limit", fields="quota_usage,config"); print("Límite publicación IG:", j.get("data") if j else e)
