import sqlite3
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime, timedelta
import calendar

DB = "panel_escolar.db"
FECHA_INICIO = "2026-02-20"  # ✅ desde aquí arrancan los porcentajes (todos inician 0% desde esta fecha)

# ===================== SQLITE (tablas) =====================
con = sqlite3.connect(DB)
cur = con.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS alumnos(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    matricula TEXT UNIQUE NOT NULL,
    promedio REAL DEFAULT 0
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS asistencias(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alumno_id INTEGER NOT NULL,
    fecha TEXT NOT NULL,              -- YYYY-MM-DD
    estado INTEGER NOT NULL,          -- 1=Asistencia, 0=Falta, 2=Retardo
    UNIQUE(alumno_id, fecha),
    FOREIGN KEY(alumno_id) REFERENCES alumnos(id) ON DELETE CASCADE
)
""")

# ✅ SESIÓN 3: CALIFICACIONES (por parcial + ponderaciones)
cur.execute("""
CREATE TABLE IF NOT EXISTS calificaciones(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alumno_id INTEGER NOT NULL,
    parcial INTEGER NOT NULL,         -- 1..N
    calificacion REAL NOT NULL,       -- 0..10
    UNIQUE(alumno_id, parcial),
    FOREIGN KEY(alumno_id) REFERENCES alumnos(id) ON DELETE CASCADE
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS config_calificaciones(
    id INTEGER PRIMARY KEY CHECK (id=1),
    num_parciales INTEGER NOT NULL DEFAULT 2,
    minima_aprobatoria REAL NOT NULL DEFAULT 6.0
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS pesos_parciales(
    parcial INTEGER PRIMARY KEY,      -- 1..N
    peso REAL NOT NULL                -- ej. 50, 50 (o 40,60) etc.
)
""")

cur.execute("INSERT OR IGNORE INTO config_calificaciones(id, num_parciales, minima_aprobatoria) VALUES(1,2,6.0)")
# pesos default si está vacío
hay_pesos = cur.execute("SELECT 1 FROM pesos_parciales LIMIT 1").fetchone()
if not hay_pesos:
    cur.execute("INSERT OR REPLACE INTO pesos_parciales(parcial, peso) VALUES(1,50)")
    cur.execute("INSERT OR REPLACE INTO pesos_parciales(parcial, peso) VALUES(2,50)")

cur.execute("CREATE INDEX IF NOT EXISTS idx_asistencias_alumno ON asistencias(alumno_id)")
cur.execute("CREATE INDEX IF NOT EXISTS idx_asistencias_fecha ON asistencias(fecha)")
cur.execute("CREATE INDEX IF NOT EXISTS idx_calif_alumno ON calificaciones(alumno_id)")
cur.execute("CREATE INDEX IF NOT EXISTS idx_calif_parcial ON calificaciones(parcial)")

con.commit()
con.close()

# ===================== HELPERS =====================
def es_numero(txt):
    try:
        float(txt)
        return True
    except ValueError:
        return False

def clamp(n, a, b):
    return max(a, min(b, n))

# ===================== TKINTER (UI) =====================
ventana = tk.Tk()
ventana.title("Panel de Seguimiento Escolar")
ventana.geometry("980x560")
ventana.resizable(False, False)

notebook = ttk.Notebook(ventana)
notebook.pack(fill="both", expand=True)

tab_alumnos = tk.Frame(notebook)
tab_asistencia = tk.Frame(notebook)
tab_calificaciones = tk.Frame(notebook)  # ✅ SESIÓN 3

notebook.add(tab_alumnos, text="Gestión de Alumnos")
notebook.add(tab_asistencia, text="Registro de Asistencia")
notebook.add(tab_calificaciones, text="Calificaciones")  # ✅ SESIÓN 3

# ===================== TAB 1: ALUMNOS =====================
frm = tk.Frame(tab_alumnos)
frm.pack(fill="x", padx=10, pady=8)

var_id = tk.StringVar(value="")  # "" = agregar, con ID = editar

tk.Label(frm, text="Nombre:").grid(row=0, column=0, sticky="w")
entry_nombre = tk.Entry(frm, width=28)
entry_nombre.grid(row=0, column=1, padx=6)

tk.Label(frm, text="Matrícula:").grid(row=0, column=2, sticky="w")
entry_matricula = tk.Entry(frm, width=18)
entry_matricula.grid(row=0, column=3, padx=6)

tk.Label(frm, text="Promedio:").grid(row=0, column=4, sticky="w")
entry_promedio = tk.Entry(frm, width=10)
entry_promedio.grid(row=0, column=5, padx=6)

tabla = ttk.Treeview(
    tab_alumnos,
    columns=("ID", "Nombre", "Matricula", "Promedio"),
    show="headings",
    height=15
)
tabla.heading("ID", text="ID")
tabla.heading("Nombre", text="Nombre")
tabla.heading("Matricula", text="Matrícula")
tabla.heading("Promedio", text="Promedio")

tabla.column("ID", width=55, anchor="center")
tabla.column("Nombre", width=430)
tabla.column("Matricula", width=170, anchor="center")
tabla.column("Promedio", width=120, anchor="center")

tabla.pack(padx=10, pady=8, fill="x")

def refrescar_alumnos():
    for i in tabla.get_children():
        tabla.delete(i)
    con = sqlite3.connect(DB)
    cur = con.cursor()
    rows = cur.execute(
        "SELECT id, nombre, matricula, promedio FROM alumnos ORDER BY nombre"
    ).fetchall()
    con.close()
    for r in rows:
        tabla.insert("", tk.END, values=r)

def limpiar_alumno():
    var_id.set("")
    entry_nombre.delete(0, tk.END)
    entry_matricula.delete(0, tk.END)
    entry_promedio.delete(0, tk.END)

def al_seleccionar_alumno(e=None):
    sel = tabla.focus()
    if not sel:
        return
    v = tabla.item(sel, "values")
    var_id.set(v[0])
    entry_nombre.delete(0, tk.END); entry_nombre.insert(0, v[1])
    entry_matricula.delete(0, tk.END); entry_matricula.insert(0, v[2])
    entry_promedio.delete(0, tk.END); entry_promedio.insert(0, v[3])

def guardar_alumno():
    nombre = entry_nombre.get().strip()
    matricula = entry_matricula.get().strip()
    prom_txt = entry_promedio.get().strip()

    if nombre == "" or matricula == "":
        messagebox.showerror("Error", "Nombre y matrícula son obligatorios.")
        return

    if prom_txt != "" and not es_numero(prom_txt):
        messagebox.showerror("Error", "Promedio debe ser número (0 a 10). Ej: 8.5")
        return

    promedio = float(prom_txt) if prom_txt != "" else 0.0
    if promedio < 0 or promedio > 10:
        messagebox.showerror("Error", "Promedio debe estar entre 0 y 10.")
        return

    con = sqlite3.connect(DB)
    cur = con.cursor()

    existe = cur.execute(
        "SELECT 1 FROM alumnos WHERE matricula=? AND id<>?",
        (matricula, int(var_id.get()) if var_id.get() else -1)
    ).fetchone() is not None

    if existe:
        con.close()
        messagebox.showerror("Error", "La matrícula ya existe. Usa otra.")
        return

    if var_id.get() == "":
        cur.execute(
            "INSERT INTO alumnos(nombre, matricula, promedio) VALUES(?,?,?)",
            (nombre, matricula, promedio)
        )
    else:
        cur.execute(
            "UPDATE alumnos SET nombre=?, matricula=?, promedio=? WHERE id=?",
            (nombre, matricula, promedio, int(var_id.get()))
        )

    con.commit()
    con.close()
    refrescar_alumnos()
    limpiar_alumno()
    refrescar_asistencia_lista()
    refrescar_calificaciones_lista()  # ✅

def borrar_alumno():
    sel = tabla.focus()
    if not sel:
        messagebox.showerror("Error", "Selecciona un alumno en la tabla.")
        return

    v = tabla.item(sel, "values")
    alumno_id = int(v[0])
    nombre = v[1]

    if not messagebox.askyesno("Confirmar", f"¿Borrar a '{nombre}'?\nSe borrarán también sus asistencias y calificaciones."):
        return

    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM alumnos WHERE id=?", (alumno_id,))
    con.commit()
    con.close()

    refrescar_alumnos()
    limpiar_alumno()
    refrescar_asistencia_lista()
    refrescar_calificaciones_lista()  # ✅

def importar_csv():
    ruta = filedialog.askopenfilename(title="Selecciona un CSV", filetypes=[("CSV", "*.csv")])
    if not ruta:
        return

    with open(ruta, "r", newline="", encoding="utf-8") as f:
        lector = csv.DictReader(f)

        if (not lector.fieldnames) or (not {"nombre", "matricula", "promedio"}.issubset(set(lector.fieldnames))):
            messagebox.showerror("Error", "CSV inválido. Encabezados requeridos: nombre,matricula,promedio")
            return

        filas = list(lector)

    con = sqlite3.connect(DB)
    cur = con.cursor()

    insertados = 0
    for fila in filas:
        n = (fila.get("nombre") or "").strip()
        m = (fila.get("matricula") or "").strip()
        ptxt = (fila.get("promedio") or "0").strip()
        p = float(ptxt) if es_numero(ptxt) else 0.0

        if not n or not m:
            continue

        cur.execute(
            "INSERT OR IGNORE INTO alumnos(nombre, matricula, promedio) VALUES(?,?,?)",
            (n, m, clamp(p, 0, 10))
        )
        insertados += cur.rowcount

    con.commit()
    con.close()

    refrescar_alumnos()
    refrescar_asistencia_lista()
    refrescar_calificaciones_lista()  # ✅
    messagebox.showinfo("Listo", f"Importación completada. Insertados: {insertados}")

def exportar_csv():
    ruta = filedialog.asksaveasfilename(
        title="Guardar CSV",
        defaultextension=".csv",
        filetypes=[("CSV", "*.csv")]
    )
    if not ruta:
        return

    con = sqlite3.connect(DB)
    cur = con.cursor()
    datos = cur.execute("SELECT nombre, matricula, promedio FROM alumnos ORDER BY nombre").fetchall()
    con.close()

    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["nombre", "matricula", "promedio"])
        for d in datos:
            w.writerow([d[0], d[1], d[2]])

    messagebox.showinfo("Listo", "Exportación completada. Ábrelo en Excel y verifica.")

tk.Button(frm, text="Guardar (Agregar/Editar)", command=guardar_alumno).grid(row=1, column=1, pady=10, sticky="w")
tk.Button(frm, text="Nuevo", command=limpiar_alumno).grid(row=1, column=2, pady=10, sticky="w")
tk.Button(frm, text="Borrar alumno", command=borrar_alumno).grid(row=1, column=3, pady=10, sticky="w")
tk.Button(frm, text="Importar CSV", command=importar_csv).grid(row=1, column=4, pady=10, sticky="w")
tk.Button(frm, text="Exportar CSV", command=exportar_csv).grid(row=1, column=5, pady=10, sticky="w")

tabla.bind("<<TreeviewSelect>>", al_seleccionar_alumno)

# ===================== TAB 2: ASISTENCIA (guardar SOLO con botón) =====================
top_bar = tk.Frame(tab_asistencia)
top_bar.pack(fill="x", padx=10, pady=8)

tk.Label(top_bar, text="Fecha (YYYY-MM-DD):").pack(side="left")

var_fecha = tk.StringVar(value=date.today().isoformat())
entry_fecha = tk.Entry(top_bar, width=12, textvariable=var_fecha)
entry_fecha.pack(side="left", padx=6)

def fecha_valida(txt):
    try:
        datetime.strptime(txt, "%Y-%m-%d")
        return True
    except ValueError:
        return False

fila_widgets = {}  # alumno_id -> dict

hay_cambios = False
def marcar_cambios():
    global hay_cambios
    hay_cambios = True

def obtener_alumnos():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    rows = cur.execute("SELECT id, nombre, matricula FROM alumnos ORDER BY nombre").fetchall()
    con.close()
    return rows

def upsert_asistencia(alumno_id, estado, fecha=None):
    fecha = fecha or var_fecha.get()
    if not fecha_valida(fecha):
        messagebox.showerror("Error", "Fecha inválida. Usa formato YYYY-MM-DD.")
        return

    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("""
        INSERT INTO asistencias(alumno_id, fecha, estado)
        VALUES(?,?,?)
        ON CONFLICT(alumno_id, fecha) DO UPDATE SET estado=excluded.estado
    """, (alumno_id, fecha, int(estado)))
    con.commit()
    con.close()

def guardar_asistencias_del_dia():
    global hay_cambios

    if not fecha_valida(var_fecha.get()):
        messagebox.showerror("Error", "Fecha inválida. Usa formato YYYY-MM-DD.")
        return

    fecha_actual = var_fecha.get()

    guardados = 0
    for alumno_id, d in fila_widgets.items():
        estado = d["estado"].get()
        if estado != -1:
            upsert_asistencia(alumno_id, estado, fecha_actual)
            guardados += 1

    hay_cambios = False
    messagebox.showinfo("Listo", f"Asistencias guardadas para {fecha_actual}.\nRegistros guardados: {guardados}")
    refrescar_porcentajes_y_alertas()

def cargar_asistencia_del_dia():
    global hay_cambios
    hay_cambios = False

    if not fecha_valida(var_fecha.get()):
        return

    con = sqlite3.connect(DB)
    cur = con.cursor()
    datos = cur.execute(
        "SELECT alumno_id, estado FROM asistencias WHERE fecha=?",
        (var_fecha.get(),)
    ).fetchall()
    con.close()

    mapa = {aid: est for aid, est in datos}
    for alumno_id, d in fila_widgets.items():
        d["estado"].set(mapa.get(alumno_id, -1))

def calcular_porcentaje(alumno_id):
    con = sqlite3.connect(DB)
    cur = con.cursor()

    total_dias = cur.execute(
        "SELECT COUNT(DISTINCT fecha) FROM asistencias WHERE fecha >= ?",
        (FECHA_INICIO,)
    ).fetchone()[0]

    presentes = cur.execute(
        "SELECT COUNT(*) FROM asistencias WHERE alumno_id=? AND fecha >= ? AND estado IN (1,2)",
        (alumno_id, FECHA_INICIO)
    ).fetchone()[0]

    con.close()

    if total_dias == 0:
        return 0.0
    return (presentes / total_dias) * 100.0

def refrescar_porcentajes_y_alertas():
    for alumno_id, d in fila_widgets.items():
        pct = calcular_porcentaje(alumno_id)
        d["lbl_pct"].config(text=f"{pct:.1f}%")
        if pct < 80:
            d["lbl_pct"].config(fg="red")
            d["lbl_nombre"].config(fg="red")
        else:
            d["lbl_pct"].config(fg="black")
            d["lbl_nombre"].config(fg="black")

def confirmar_cambio_de_fecha():
    if not hay_cambios:
        return True
    return messagebox.askyesno(
        "Cambios sin guardar",
        "Tienes cambios sin guardar en esta fecha.\n\n¿Quieres cambiar de día SIN guardar?"
    )

def set_fecha(nueva):
    if not fecha_valida(nueva):
        messagebox.showerror("Error", "Fecha inválida. Usa formato YYYY-MM-DD.")
        return

    if not confirmar_cambio_de_fecha():
        return

    var_fecha.set(nueva)
    cargar_asistencia_del_dia()
    refrescar_porcentajes_y_alertas()

def mover_dia(delta):
    if not fecha_valida(var_fecha.get()):
        messagebox.showerror("Error", "Fecha inválida. Usa formato YYYY-MM-DD.")
        return
    d = datetime.strptime(var_fecha.get(), "%Y-%m-%d").date()
    set_fecha((d + timedelta(days=delta)).isoformat())

def reiniciar_asistencias_desde_inicio():
    if not messagebox.askyesno(
        "Reiniciar asistencias",
        f"Esto borrará TODAS las asistencias desde {FECHA_INICIO}.\n\n¿Continuar?"
    ):
        return

    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM asistencias WHERE fecha >= ?", (FECHA_INICIO,))
    con.commit()
    con.close()

    cargar_asistencia_del_dia()
    refrescar_porcentajes_y_alertas()
    messagebox.showinfo("Listo", f"Asistencias reiniciadas desde {FECHA_INICIO}. Ahora todos están en 0%.")

tk.Button(top_bar, text="◀ Día", command=lambda: mover_dia(-1)).pack(side="left", padx=4)
tk.Button(top_bar, text="Hoy", command=lambda: set_fecha(date.today().isoformat())).pack(side="left", padx=4)
tk.Button(top_bar, text="Día ▶", command=lambda: mover_dia(1)).pack(side="left", padx=4)

def abrir_calendario():
    base = date.today() if not fecha_valida(var_fecha.get()) else datetime.strptime(var_fecha.get(), "%Y-%m-%d").date()
    win = tk.Toplevel(ventana)
    win.title("Seleccionar fecha")
    win.resizable(False, False)

    var_mes = tk.IntVar(value=base.month)
    var_anio = tk.IntVar(value=base.year)

    head = tk.Frame(win)
    head.pack(padx=10, pady=8)

    tk.Label(head, text="Mes:").grid(row=0, column=0)
    tk.Spinbox(head, from_=1, to=12, width=5, textvariable=var_mes).grid(row=0, column=1, padx=6)

    tk.Label(head, text="Año:").grid(row=0, column=2)
    tk.Spinbox(head, from_=2000, to=2100, width=7, textvariable=var_anio).grid(row=0, column=3, padx=6)

    cuerpo = tk.Frame(win)
    cuerpo.pack(padx=10, pady=8)

    for i, dname in enumerate(["L", "M", "X", "J", "V", "S", "D"]):
        tk.Label(cuerpo, text=dname, width=4).grid(row=0, column=i)

    def pintar():
        for w in cuerpo.grid_slaves():
            if w.grid_info().get("row", 0) >= 1:
                w.destroy()

        cal = calendar.Calendar(firstweekday=0)
        semanas = cal.monthdayscalendar(var_anio.get(), var_mes.get())

        for r, semana in enumerate(semanas, start=1):
            for c, dia in enumerate(semana):
                if dia == 0:
                    tk.Label(cuerpo, text="", width=4).grid(row=r, column=c)
                else:
                    tk.Button(
                        cuerpo, text=str(dia), width=4,
                        command=lambda dd=dia: (set_fecha(date(var_anio.get(), var_mes.get(), dd).isoformat()), win.destroy())
                    ).grid(row=r, column=c)

    tk.Button(head, text="Actualizar", command=pintar).grid(row=0, column=4, padx=8)
    pintar()

tk.Button(top_bar, text="📅 Calendario", command=abrir_calendario).pack(side="left", padx=8)
tk.Button(top_bar, text="Guardar asistencias", command=guardar_asistencias_del_dia).pack(side="left", padx=10)
tk.Button(top_bar, text=f"Reiniciar desde {FECHA_INICIO}", command=reiniciar_asistencias_desde_inicio).pack(side="left", padx=10)

tk.Label(top_bar, text="(Asistencia y Retardo cuentan como presente)").pack(side="right")

entry_fecha.bind("<Return>", lambda e: set_fecha(var_fecha.get()))
entry_fecha.bind("<FocusOut>", lambda e: set_fecha(var_fecha.get()) if fecha_valida(var_fecha.get()) else None)

contenedor = tk.Frame(tab_asistencia)
contenedor.pack(fill="both", expand=True, padx=10, pady=6)

canvas = tk.Canvas(contenedor, height=430)
scroll = tk.Scrollbar(contenedor, orient="vertical", command=canvas.yview)
frame_lista = tk.Frame(canvas)

frame_lista.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
canvas.create_window((0, 0), window=frame_lista, anchor="nw")
canvas.configure(yscrollcommand=scroll.set)

canvas.pack(side="left", fill="both", expand=True)
scroll.pack(side="right", fill="y")

hdr = tk.Frame(frame_lista)
hdr.pack(fill="x")

tk.Label(hdr, text="Alumno", width=44, anchor="w").grid(row=0, column=0, padx=2)
tk.Label(hdr, text="Asist.", width=8).grid(row=0, column=1)
tk.Label(hdr, text="Falta", width=8).grid(row=0, column=2)
tk.Label(hdr, text="Ret.", width=8).grid(row=0, column=3)
tk.Label(hdr, text="% Asist.", width=10).grid(row=0, column=4)

def refrescar_asistencia_lista():
    for w in frame_lista.pack_slaves():
        if w is hdr:
            continue
        w.destroy()
    fila_widgets.clear()

    for (aid, nombre, mat) in obtener_alumnos():
        fila = tk.Frame(frame_lista)
        fila.pack(fill="x", pady=1)

        var_estado = tk.IntVar(value=-1)

        lbl_nombre = tk.Label(fila, text=f"{nombre}  ({mat})", width=44, anchor="w")
        lbl_nombre.grid(row=0, column=0, padx=2)

        def marcar(estado, aid=aid):
            var_estado.set(estado)
            marcar_cambios()

        tk.Radiobutton(fila, variable=var_estado, value=1, command=lambda: marcar(1), width=6).grid(row=0, column=1)
        tk.Radiobutton(fila, variable=var_estado, value=0, command=lambda: marcar(0), width=6).grid(row=0, column=2)
        tk.Radiobutton(fila, variable=var_estado, value=2, command=lambda: marcar(2), width=6).grid(row=0, column=3)

        lbl_pct = tk.Label(fila, text="0.0%", width=10)
        lbl_pct.grid(row=0, column=4)

        fila_widgets[aid] = {"estado": var_estado, "lbl_pct": lbl_pct, "lbl_nombre": lbl_nombre}

    cargar_asistencia_del_dia()
    refrescar_porcentajes_y_alertas()

tk.Button(top_bar, text="Recargar lista", command=refrescar_asistencia_lista).pack(side="left", padx=8)

# ===================== TAB 3: CALIFICACIONES (SESIÓN 3) =====================
top_cal = tk.Frame(tab_calificaciones)
top_cal.pack(fill="x", padx=10, pady=8)

def obtener_config_calif():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    num, min_ap = cur.execute("SELECT num_parciales, minima_aprobatoria FROM config_calificaciones WHERE id=1").fetchone()
    pesos = cur.execute("SELECT parcial, peso FROM pesos_parciales ORDER BY parcial").fetchall()
    con.close()
    pesos_dict = {p: w for p, w in pesos}
    return int(num), float(min_ap), pesos_dict

def guardar_config_calif(num_parciales, minima_aprobatoria, pesos_dict):
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("UPDATE config_calificaciones SET num_parciales=?, minima_aprobatoria=? WHERE id=1", (int(num_parciales), float(minima_aprobatoria)))
    # limpia pesos extra y guarda nuevos
    cur.execute("DELETE FROM pesos_parciales")
    for p in range(1, int(num_parciales) + 1):
        cur.execute("INSERT INTO pesos_parciales(parcial, peso) VALUES(?,?)", (p, float(pesos_dict.get(p, 0))))
    con.commit()
    con.close()

def cargar_calificaciones():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    rows = cur.execute("SELECT alumno_id, parcial, calificacion FROM calificaciones").fetchall()
    con.close()
    mapa = {}
    for aid, par, cal in rows:
        mapa.setdefault(aid, {})[int(par)] = float(cal)
    return mapa

def calcular_promedio_ponderado(aid, num_parciales, pesos_dict, califs_alumno):
    # pesos en porcentaje (pueden sumar 100 o no; normalizamos)
    pesos = [float(pesos_dict.get(p, 0.0)) for p in range(1, num_parciales + 1)]
    suma_pesos = sum(pesos)

    # si no hay pesos válidos, usamos iguales
    if suma_pesos <= 0:
        pesos = [1.0] * num_parciales
        suma_pesos = float(num_parciales)

    total = 0.0
    usado = 0.0
    for i, p in enumerate(range(1, num_parciales + 1)):
        if p in califs_alumno:
            w = pesos[i]
            total += califs_alumno[p] * w
            usado += w

    if usado <= 0:
        return 0.0

    # promedio sobre los pesos usados (si faltan parciales no “castiga” por defecto)
    return total / usado

# Config UI
num_ini, min_ini, pesos_ini = obtener_config_calif()

tk.Label(top_cal, text="Núm. parciales:").pack(side="left")
var_num_parciales = tk.IntVar(value=num_ini)
spin_parc = tk.Spinbox(top_cal, from_=1, to=6, width=4, textvariable=var_num_parciales)
spin_parc.pack(side="left", padx=6)

tk.Label(top_cal, text="Mín. aprobatoria:").pack(side="left")
var_min_ap = tk.StringVar(value=str(min_ini))
entry_min = tk.Entry(top_cal, width=6, textvariable=var_min_ap)
entry_min.pack(side="left", padx=6)

pesos_frame = tk.Frame(tab_calificaciones)
pesos_frame.pack(fill="x", padx=10)

var_pesos = {}  # parcial -> StringVar
def reconstruir_pesos():
    for w in pesos_frame.winfo_children():
        w.destroy()
    var_pesos.clear()

    n = int(var_num_parciales.get())
    tk.Label(pesos_frame, text="Ponderaciones (%):").grid(row=0, column=0, sticky="w")
    for p in range(1, n + 1):
        tk.Label(pesos_frame, text=f"P{p}:").grid(row=0, column=p*2-1, padx=(10,2))
        sv = tk.StringVar(value=str(pesos_ini.get(p, 0)))
        var_pesos[p] = sv
        tk.Entry(pesos_frame, width=5, textvariable=sv).grid(row=0, column=p*2, padx=(0,6))

reconstruir_pesos()

# Lista (scroll) de calificaciones
contenedor_cal = tk.Frame(tab_calificaciones)
contenedor_cal.pack(fill="both", expand=True, padx=10, pady=6)

canvas_cal = tk.Canvas(contenedor_cal, height=370)
scroll_cal = tk.Scrollbar(contenedor_cal, orient="vertical", command=canvas_cal.yview)
frame_cal = tk.Frame(canvas_cal)

frame_cal.bind("<Configure>", lambda e: canvas_cal.configure(scrollregion=canvas_cal.bbox("all")))
canvas_cal.create_window((0, 0), window=frame_cal, anchor="nw")
canvas_cal.configure(yscrollcommand=scroll_cal.set)

canvas_cal.pack(side="left", fill="both", expand=True)
scroll_cal.pack(side="right", fill="y")

hdr_cal = tk.Frame(frame_cal)
hdr_cal.pack(fill="x")

calif_widgets = {}  # aid -> {"vars": {p: StringVar}, "lbl_nom": Label, "lbl_prom": Label}

def guardar_todo_calificaciones():
    # validar config
    n = int(var_num_parciales.get())
    if not es_numero(var_min_ap.get()):
        messagebox.showerror("Error", "La mínima aprobatoria debe ser número (ej. 6).")
        return
    minima = clamp(float(var_min_ap.get()), 0, 10)

    pesos_dict = {}
    for p in range(1, n + 1):
        txt = (var_pesos[p].get() or "").strip()
        if txt == "":
            pesos_dict[p] = 0.0
        else:
            if not es_numero(txt):
                messagebox.showerror("Error", f"Peso de P{p} inválido. Debe ser número.")
                return
            pesos_dict[p] = max(0.0, float(txt))

    # guardar config
    guardar_config_calif(n, minima, pesos_dict)

    # guardar calificaciones
    con = sqlite3.connect(DB)
    cur = con.cursor()

    # guardamos solo las que estén llenas y válidas
    for aid, d in calif_widgets.items():
        califs_al = {}
        for p in range(1, n + 1):
            txt = d["vars"][p].get().strip()
            if txt == "":
                continue
            if not es_numero(txt):
                con.close()
                messagebox.showerror("Error", f"Calificación inválida en {d['nombre']} P{p}. Usa números 0-10.")
                return
            cal = clamp(float(txt), 0, 10)
            califs_al[p] = cal
            cur.execute("""
                INSERT INTO calificaciones(alumno_id, parcial, calificacion)
                VALUES(?,?,?)
                ON CONFLICT(alumno_id, parcial) DO UPDATE SET calificacion=excluded.calificacion
            """, (aid, p, cal))

        # recalcular promedio y actualizar alumnos.promedio
        prom = calcular_promedio_ponderado(aid, n, pesos_dict, califs_al)
        cur.execute("UPDATE alumnos SET promedio=? WHERE id=?", (round(prom, 2), aid))

    con.commit()
    con.close()

    refrescar_calificaciones_lista()
    refrescar_alumnos()
    messagebox.showinfo("Listo", "Calificaciones guardadas y promedios actualizados.")

def refrescar_calificaciones_lista():
    # reconstruir header según N
    for w in frame_cal.pack_slaves():
        if w is hdr_cal:
            continue
        w.destroy()
    for w in hdr_cal.winfo_children():
        w.destroy()
    calif_widgets.clear()

    n, minima, pesos_dict = obtener_config_calif()
    var_num_parciales.set(n)
    var_min_ap.set(str(minima))

    # reconstruir ponderaciones con valores de BD
    global pesos_ini
    pesos_ini = pesos_dict
    reconstruir_pesos()

    # header
    tk.Label(hdr_cal, text="Alumno", width=36, anchor="w").grid(row=0, column=0, padx=2)
    for p in range(1, n + 1):
        tk.Label(hdr_cal, text=f"P{p}", width=6).grid(row=0, column=p, padx=2)
    tk.Label(hdr_cal, text="Prom.", width=8).grid(row=0, column=n+1, padx=2)

    mapa_cal = cargar_calificaciones()

    for (aid, nombre, mat) in obtener_alumnos():
        fila = tk.Frame(frame_cal)
        fila.pack(fill="x", pady=1)

        lbl_nom = tk.Label(fila, text=f"{nombre} ({mat})", width=36, anchor="w")
        lbl_nom.grid(row=0, column=0, padx=2)

        vars_parc = {}
        for p in range(1, n + 1):
            sv = tk.StringVar(value="")
            if aid in mapa_cal and p in mapa_cal[aid]:
                sv.set(str(mapa_cal[aid][p]))
            vars_parc[p] = sv
            tk.Entry(fila, width=6, textvariable=sv).grid(row=0, column=p, padx=2)

        lbl_prom = tk.Label(fila, text="0.00", width=8)
        lbl_prom.grid(row=0, column=n+1, padx=2)

        calif_widgets[aid] = {"vars": vars_parc, "lbl_nom": lbl_nom, "lbl_prom": lbl_prom, "nombre": nombre}

    # aplicar promedios + resaltado
    aplicar_promedios_y_alertas()

def aplicar_promedios_y_alertas():
    n, minima, pesos_dict = obtener_config_calif()
    for aid, d in calif_widgets.items():
        califs_al = {}
        for p in range(1, n + 1):
            txt = d["vars"][p].get().strip()
            if txt != "" and es_numero(txt):
                califs_al[p] = clamp(float(txt), 0, 10)

        prom = calcular_promedio_ponderado(aid, n, pesos_dict, califs_al)
        d["lbl_prom"].config(text=f"{prom:.2f}")

        if prom < minima:
            d["lbl_nom"].config(fg="red")
            d["lbl_prom"].config(fg="red")
        else:
            d["lbl_nom"].config(fg="black")
            d["lbl_prom"].config(fg="black")

def guardar_solo_config_y_reconstruir():
    # guardar config y reconstruir tabla (sin forzar guardado de calificaciones)
    if not es_numero(var_min_ap.get()):
        messagebox.showerror("Error", "La mínima aprobatoria debe ser número (ej. 6).")
        return
    minima = clamp(float(var_min_ap.get()), 0, 10)

    n = int(var_num_parciales.get())
    pesos_dict = {}
    for p in range(1, n + 1):
        txt = (var_pesos.get(p).get() if p in var_pesos else "").strip()
        if txt == "":
            pesos_dict[p] = 0.0
        else:
            if not es_numero(txt):
                messagebox.showerror("Error", f"Peso de P{p} inválido.")
                return
            pesos_dict[p] = max(0.0, float(txt))

    guardar_config_calif(n, minima, pesos_dict)
    refrescar_calificaciones_lista()

tk.Button(top_cal, text="Guardar config", command=guardar_solo_config_y_reconstruir).pack(side="left", padx=10)
tk.Button(top_cal, text="Guardar calificaciones", command=guardar_todo_calificaciones).pack(side="left", padx=10)
tk.Button(top_cal, text="Recalcular", command=aplicar_promedios_y_alertas).pack(side="left", padx=10)

# cuando cambie el spinbox, reconstruimos ponderaciones (visual) y luego lista
def on_cambio_num_parciales():
    reconstruir_pesos()
    # no guardamos todavía; solo reconstruimos tabla con ese N (temporal)
    refrescar_calificaciones_lista()

spin_parc.bind("<Return>", lambda e: on_cambio_num_parciales())
spin_parc.bind("<FocusOut>", lambda e: on_cambio_num_parciales())

# ===================== INIT =====================
refrescar_alumnos()
refrescar_asistencia_lista()
refrescar_calificaciones_lista()
ventana.mainloop()