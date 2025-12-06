# Gestor-python-
Gestor de inventario en lenguaje python 

# main.py
# Gestor de Inventario para Supermercado — Versión Extendida
# Python + MySQL — Diseñado para uso real en tienda

import datetime
import re
from tabulate import tabulate
from models.product import Product
from models.supplier import Supplier
from models.stock import StockMovement

# Instalable con: pip install tabulate
# Si no lo tienes, comenta las líneas de tabulate y usa prints simples

def clear_screen():
    """Limpia la pantalla (multiplataforma)"""
    import os
    os.system('cls' if os.name == 'nt' else 'clear')

def pause():
    input("\n⏎ Presiona Enter para continuar...")

def validate_sku(sku: str) -> bool:
    """Valida SKU: alfanumérico, entre 3-20 caracteres, sin espacios"""
    return bool(re.match(r"^[A-Za-z0-9._-]{3,20}$", sku.strip()))

def get_product_by_search():
    """Busca producto por SKU o nombre (case-insensitive, parcial)"""
    term = input("🔍 Buscar producto (SKU o nombre): ").strip()
    if not term:
        return []

    conn = Product.__dict__  # Solo para acceder al DB_CONFIG indirectamente; mejorable con refactor
    # Alternativa: mover esta lógica a models/product.py como método estático
    import mysql.connector
    from config import DB_CONFIG

    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT product_id, sku, name, current_stock, price, reorder_point
            FROM products
            WHERE sku LIKE %s OR name LIKE %s
            ORDER BY 
                CASE WHEN sku = %s THEN 0 ELSE 1 END,
                current_stock ASC
        """, (f"%{term}%", f"%{term}%", term))
        results = cursor.fetchall()
        return results
    except Exception as e:
        print(f"❌ Error en búsqueda: {e}")
        return []
    finally:
        cursor.close()
        conn.close()

def show_movement_history(product_id):
    """Muestra historial de movimientos de un producto"""
    import mysql.connector
    from config import DB_CONFIG
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT 
                sm.movement_id,
                sm.type,
                sm.quantity,
                sm.reason,
                s.name as supplier_name,
                sm.created_at
            FROM stock_movements sm
            LEFT JOIN suppliers s ON sm.supplier_id = s.supplier_id
            WHERE sm.product_id = %s
            ORDER BY sm.created_at DESC
            LIMIT 20
        """, (product_id,))
        movements = cursor.fetchall()

        if not movements:
            print("📭 Sin movimientos registrados.")
            return

        table = []
        for m in movements:
            table.append([
                m['movement_id'],
                m['type'],
                m['quantity'],
                m['reason'][:30],
                m['supplier_name'] or "—",
                m['created_at'].strftime("%Y-%m-%d %H:%M")
            ])

        print("\n📋 Últimos movimientos (máx. 20):")
        print(tabulate(table, headers=["ID", "Tipo", "Cant.", "Motivo", "Proveedor", "Fecha"], tablefmt="fancy_grid"))

    except Exception as e:
        print(f"❌ Error al cargar historial: {e}")
    finally:
        cursor.close()
        conn.close()

def report_daily_summary():
    """Reporte de movimientos del día actual"""
    today = datetime.date.today()
    import mysql.connector
    from config import DB_CONFIG
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor(dictionary=True)

        # Entradas
        cursor.execute("""
            SELECT COUNT(*) as total, SUM(quantity) as units, 
                   COUNT(DISTINCT product_id) as products
            FROM stock_movements 
            WHERE type = 'IN' AND DATE(created_at) = %s
        """, (today,))
        in_data = cursor.fetchone()

        # Salidas
        cursor.execute("""
            SELECT COUNT(*) as total, SUM(quantity) as units,
                   COUNT(DISTINCT product_id) as products
            FROM stock_movements 
            WHERE type = 'OUT' AND DATE(created_at) = %s
        """, (today,))
        out_data = cursor.fetchone()

        print(f"\n📅 REPORTE DIARIO — {today.strftime('%d/%m/%Y')}")
        print("="*60)
        print(f"📥 ENTRADAS:  {in_data['total'] or 0} movimientos | {in_data['units'] or 0} unidades | {in_data['products'] or 0} productos")
        print(f"📤 SALIDAS:   {out_data['total'] or 0} movimientos | {out_data['units'] or 0} unidades | {out_data['products'] or 0} productos")
        print("="*60)

        # Top 3 productos más movidos
        cursor.execute("""
            SELECT 
                p.name,
                SUM(CASE WHEN sm.type = 'IN' THEN sm.quantity ELSE 0 END) as in_qty,
                SUM(CASE WHEN sm.type = 'OUT' THEN sm.quantity ELSE 0 END) as out_qty
            FROM stock_movements sm
            JOIN products p ON sm.product_id = p.product_id
            WHERE DATE(sm.created_at) = %s
            GROUP BY p.product_id, p.name
            ORDER BY (in_qty + out_qty) DESC
            LIMIT 3
        """, (today,))
        top = cursor.fetchall()

        if top:
            print("\n🔝 Top 3 productos con más movimiento hoy:")
            top_table = [[item['name'][:25], item['in_qty'], item['out_qty']] for item in top]
            print(tabulate(top_table, headers=["Producto", "Entradas", "Salidas"], tablefmt="grid"))

    except Exception as e:
        print(f"❌ Error en reporte diario: {e}")
    finally:
        cursor.close()
        conn.close()

# ===== MENÚS PRINCIPALES =====

def menu_catalogo():
    while True:
        clear_screen()
        print("📦 CATÁLOGO DE PRODUCTOS")
        print("="*50)
        print("1. ➕ Agregar nuevo producto")
        print("2. 🔍 Buscar y gestionar producto")
        print("3. 📋 Listar todos los productos")
        print("4. 📊 Productos con bajo stock")
        print("0. ← Volver al menú principal")
        print("-"*50)

        opt = input("Opción: ").strip()

        if opt == "1":
            crear_producto_interactivo()
        elif opt == "2":
            gestionar_producto_por_busqueda()
        elif opt == "3":
            ver_inventario_completo()
        elif opt == "4":
            dashboard_reposicion()
        elif opt == "0":
            break
        else:
            print("⚠️ Opción inválida.")
            pause()

def menu_movimientos():
    while True:
        clear_screen()
        print("🚚 MOVIMIENTOS DE STOCK")
        print("="*50)
        print("1. ➕ Registrar ENTRADA (compra a proveedor)")
        print("2. ➖ Registrar SALIDA (venta, ajuste, pérdida)")
        print("3. 📜 Ver historial de movimientos (hoy)")
        print("4. 📊 Reporte diario de movimientos")
        print("0. ← Volver")
        print("-"*50)

        opt = input("Opción: ").strip()

        if opt == "1":
            registrar_entrada()
        elif opt == "2":
            registrar_salida()
        elif opt == "3":
            ver_historial_hoy()
        elif opt == "4":
            report_daily_summary()
            pause()
        elif opt == "0":
            break
        else:
            print("⚠️ Opción inválida.")
            pause()

def menu_proveedores():
    while True:
        clear_screen()
        print("📞 PROVEEDORES")
        print("="*50)
        print("1. ➕ Agregar nuevo proveedor")
        print("2. 🔗 Vincular proveedor a producto")
        print("3. 📋 Listar todos los proveedores")
        print("4. 🔍 Ver proveedores de un producto")
        print("0. ← Volver")
        print("-"*50)

        opt = input("Opción: ").strip()

        if opt == "1":
            crear_proveedor()
        elif opt == "2":
            vincular_proveedor_a_producto()
        elif opt == "3":
            listar_proveedores()
        elif opt == "4":
            ver_proveedores_de_producto()
        elif opt == "0":
            break
        else:
            print("⚠️ Opción inválida.")
            pause()

def menu_dashboard():
    clear_screen()
    print("📊 DASHBOARD DE GESTIÓN")
    print("="*70)
    
    # Bajo stock
    bajos = Product.get_low_stock()
    print(f"\n🚨 Productos en punto de reposición: {len(bajos)}")
    if bajos:
        table_bajos = [[p['sku'], p['name'][:30], p['current_stock'], p['reorder_point']] for p in bajos]
        print(tabulate(table_bajos, headers=["SKU", "Producto", "Stock", "Reorder"], tablefmt="grid"))
    else:
        print("✅ Todos los productos están bien abastecidos.")

    # Productos agotados
    import mysql.connector
    from config import DB_CONFIG
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT COUNT(*) as total FROM products WHERE current_stock = 0")
        agotados = cursor.fetchone()['total']
        print(f"\n⚠️ Productos agotados: {agotados}")
    finally:
        cursor.close()
        conn.close()

    # Total valorizado del inventario
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SELECT SUM(current_stock * price) as total_value FROM products")
        valor = cursor.fetchone()[0] or 0
        print(f"\n💰 Valor total del inventario: ${valor:,.2f}")
    finally:
        cursor.close()
        conn.close()

    print("\n" + "="*70)
    pause()

# ===== FUNCIONES AUXILIARES INTERACTIVAS =====

def crear_producto_interactivo():
    clear_screen()
    print("🆕 CREAR NUEVO PRODUCTO")
    print("-"*40)

    while True:
        sku = input("SKU (3-20 alfanumérico, ej. ARROZ_1KG): ").strip()
        if not sku:
            print("❌ El SKU no puede estar vacío.")
            continue
        if not validate_sku(sku):
            print("❌ Formato inválido. Usa letras, números, guiones o puntos. Mín. 3 caracteres.")
            continue
        # Verificar unicidad
        import mysql.connector
        from config import DB_CONFIG
        try:
            conn = mysql.connector.connect(**DB_CONFIG)
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM products WHERE sku = %s", (sku,))
            if cursor.fetchone():
                print(f"❌ SKU '{sku}' ya existe. Usa otro.")
                continue
        finally:
            cursor.close()
            conn.close()
        break

    name = input("Nombre del producto: ").strip()
    while not name:
        name = input("❌ Nombre obligatorio: ").strip()

    try:
        price = float(input("Precio unitario ($): ").strip())
        if price < 0:
            raise ValueError
    except ValueError:
        print("❌ Precio inválido.")
        return

    img = input("URL de imagen (Enter para omitir): ").strip() or None
    reorder = input("Punto de reposición (Enter para 10): ").strip()
    reorder = int(reorder) if reorder.isdigit() else 10
    if reorder < 0:
        reorder = 10

    confirm = input(f"\n¿Confirmar creación?\n  SKU: {sku}\n  Nombre: {name}\n  Precio: ${price:.2f}\n  Reorder: {reorder}\n(s/n): ").lower()
    if confirm != 's':
        print("❌ Operación cancelada.")
        return

    try:
        pid = Product.create(sku, name, price, img, reorder_point=reorder)
        print(f"\n✅ Producto creado exitosamente (ID: {pid})")
        
        # ¿Registrar stock inicial?
        if input("¿Registrar stock inicial ahora? (s/n): ").lower() == 's':
            qty = int(input("Cantidad inicial: "))
            reason = "Stock inicial"
            StockMovement.add(pid, 'IN', qty, reason)
            print(f"✅ {qty} unidades agregadas. Stock actual: {qty}")

    except Exception as e:
        print(f"❌ Error al crear producto: {e}")

    pause()

def gestionar_producto_por_busqueda():
    clear_screen()
    print("🔍 BUSCAR PRODUCTO PARA GESTIONAR")
    resultados = get_product_by_search()
    if not resultados:
        print("❌ No se encontraron productos.")
        pause()
        return

    print(f"\n🔎 Encontrados {len(resultados)} resultado(s):")
    table = [[p['product_id'], p['sku'], p['name'][:30], p['current_stock'], f"${p['price']:.2f}"] for p in resultados]
    print(tabulate(table, headers=["ID", "SKU", "Nombre", "Stock", "Precio"], tablefmt="fancy_grid"))

    try:
        pid = int(input("\nIngresa el ID del producto a gestionar (0 para cancelar): "))
        if pid == 0:
            return
        producto = Product.get_by_id(pid)
        if not producto:
            print("❌ ID no válido.")
            pause()
            return
    except ValueError:
        print("❌ Entrada inválida.")
        pause()
        return

    # Menú de gestión por producto
    while True:
        clear_screen()
        print(f"🔧 GESTIÓN: {producto['name']} (ID: {producto['product_id']})")
        print(f"   SKU: {producto['sku']} | Stock: {producto['current_stock']} | Precio: ${producto['price']:.2f}")
        print("-"*60)
        print("1. ➕ Registrar ENTRADA")
        print("2. ➖ Registrar SALIDA")
        print("3. 📜 Ver historial de movimientos")
        print("4. ✏️  Actualizar precio o reorder point")
        print("5. 🗑️  Eliminar producto (solo si stock=0)")
        print("0. ← Volver")
        
        opt = input("Opción: ").strip()
        
        if opt == "1":
            registrar_entrada(pid=pid)
        elif opt == "2":
            registrar_salida(pid=pid)
        elif opt == "3":
            show_movement_history(pid)
            pause()
        elif opt == "4":
            actualizar_precio_o_reorder(pid)
        elif opt == "5":
            eliminar_producto(pid)
        elif opt == "0":
            break
        else:
            print("⚠️ Opción inválida.")
            pause()

def registrar_entrada(pid=None):
    clear_screen()
    print("📥 REGISTRAR ENTRADA DE STOCK")
    print("-"*40)

    if not pid:
        resultados = get_product_by_search()
        if not resultados:
            print("❌ Busca un producto primero.")
            pause()
            return
        pid = resultados[0]['product_id']  # O permitir selección
        if len(resultados) > 1:
            print("Varios resultados. Selecciona uno:")
            for p in resultados:
                print(f"{p['product_id']}. {p['name']} ({p['sku']})")
            try:
                pid = int(input("ID: "))
            except:
                print("❌ Cancelado.")
                return

    producto = Product.get_by_id(pid)
    if not producto:
        print("❌ Producto no encontrado.")
        pause()
        return

    print(f"Producto: {producto['name']} | Stock actual: {producto['current_stock']}")
    
    try:
        qty = int(input("Cantidad recibida: ").strip())
        if qty <= 0:
            raise ValueError
    except ValueError:
        print("❌ Cantidad debe ser entero positivo.")
        return

    reason = input("Motivo (ej. 'Pedido semanal', 'Reposición'): ").strip() or "Entrada de stock"

    # Seleccionar proveedor
    proveedores = Supplier.get_all()
    supplier_id = None
    if proveedores:
        print("\nProveedores disponibles:")
        for p in proveedores:
            print(f"{p['supplier_id']}. {p['name']}")
        sid_input = input("ID del proveedor (Enter para omitir): ").strip()
        if sid_input.isdigit():
            supplier_id = int(sid_input)
    else:
        print("ℹ️ No hay proveedores registrados.")

    confirm = input(f"\n¿Confirmar entrada de {qty} unidades? (s/n): ").lower()
    if confirm == 's':
        try:
            StockMovement.add(pid, 'IN', qty, reason, supplier_id)
            nuevo_stock = producto['current_stock'] + qty
            print(f"\n✅ Entrada registrada. Nuevo stock: {nuevo_stock}")
        except Exception as e:
            print(f"❌ Error: {e}")
    else:
        print("❌ Cancelado.")
    pause()

def registrar_salida(pid=None):
    clear_screen()
    print("📤 REGISTRAR SALIDA DE STOCK")
    print("-"*40)

    if not pid:
        resultados = get_product_by_search()
        if not resultados:
            print("❌ Busca un producto primero.")
            pause()
            return
        pid = resultados[0]['product_id']
        if len(resultados) > 1:
            print("Varios resultados. Selecciona uno:")
            for p in resultados:
                print(f"{p['product_id']}. {p['name']} ({p['sku']})")
            try:
                pid = int(input("ID: "))
            except:
                print("❌ Cancelado.")
                return

    producto = Product.get_by_id(pid)
    if not producto:
        print("❌ Producto no encontrado.")
        pause()
        return

    print(f"Producto: {producto['name']} | Stock actual: {producto['current_stock']}")
    
    if producto['current_stock'] <= 0:
        print("⚠️ ¡No hay stock disponible!")
        pause()
        return

    try:
        qty = int(input("Cantidad a retirar: ").strip())
        if qty <= 0:
            raise ValueError
        if qty > producto['current_stock']:
            print(f"⚠️ Solo hay {producto['current_stock']} unidades disponibles.")
            if input("¿Forzar salida? (pierde trazabilidad) (s/n): ").lower() != 's':
                return
    except ValueError:
        print("❌ Cantidad inválida.")
        return

    print("\nTipos comunes de salida:")
    print("1. Venta")
    print("2. Ajuste por pérdida/rotura")
    print("3. Traslado a otra tienda")
    print("4. Otro")
    tipo_input = input("Selecciona (1-4) o describe: ").strip()
    reason_map = {"1": "Venta", "2": "Pérdida/Rotura", "3": "Traslado"}
    reason = reason_map.get(tipo_input, tipo_input) if tipo_input in reason_map else tipo_input

    confirm = input(f"\n¿Confirmar salida de {qty} unidades? (s/n): ").lower()
    if confirm == 's':
        try:
            StockMovement.add(pid, 'OUT', qty, reason)
            nuevo_stock = producto['current_stock'] - qty
            print(f"\n✅ Salida registrada. Nuevo stock: {nuevo_stock}")
            if nuevo_stock <= producto['reorder_point']:
                print(f"🚨 ¡ATENCIÓN! Stock ({nuevo_stock}) ≤ punto de reposición ({producto['reorder_point']})")
        except Exception as e:
            print(f"❌ Error: {e}")
    else:
        print("❌ Cancelado.")
    pause()

def actualizar_precio_o_reorder(product_id):
    producto = Product.get_by_id(product_id)
    if not producto:
        return

    print(f"\n✏️  ACTUALIZAR: {producto['name']}")
    print(f"   Precio actual: ${producto['price']:.2f}")
    print(f"   Reorder point actual: {producto['reorder_point']}")

    import mysql.connector
    from config import DB_CONFIG

    try:
        nuevo_precio = input("Nuevo precio (Enter para mantener): ").strip()
        nuevo_reorder = input("Nuevo punto de reposición (Enter para mantener): ").strip()

        updates = []
        params = []
        if nuevo_precio:
            try:
                precio = float(nuevo_precio)
                if precio < 0:
                    raise ValueError
                updates.append("price = %s")
                params.append(precio)
            except ValueError:
                print("❌ Precio inválido.")
                return
        if nuevo_reorder:
            try:
                reorder = int(nuevo_reorder)
                if reorder < 0:
                    raise ValueError
                updates.append("reorder_point = %s")
                params.append(reorder)
            except ValueError:
                print("❌ Reorder point inválido.")
                return

        if not updates:
            print("ℹ️ Nada que actualizar.")
            return

        params.append(product_id)
        query = f"UPDATE products SET {', '.join(updates)} WHERE product_id = %s"

        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        print("✅ Actualización exitosa.")
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        cursor.close()
        conn.close()
    pause()

def eliminar_producto(product_id):
    producto = Product.get_by_id(product_id)
    if not producto:
        return

    if producto['current_stock'] > 0:
        print(f"❌ No se puede eliminar: aún hay {producto['current_stock']} unidades en stock.")
        print("Primero registra salidas hasta dejarlo en 0.")
        pause()
        return

    confirm = input(f"⚠️ ¿Eliminar PERMANENTEMENTE '{producto['name']}' (ID: {product_id})? (escribe 'ELIMINAR' para confirmar): ")
    if confirm != "ELIMINAR":
        print("❌ Cancelado.")
        return

    import mysql.connector
    from config import DB_CONFIG
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
        conn.commit()
        print(f"🗑️ Producto eliminado.")
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        cursor.close()
        conn.close()
    pause()

def crear_proveedor():
    clear_screen()
    print("🆕 NUEVO PROVEEDOR")
    name = input("Nombre: ").strip()
    if not name:
        print("❌ Nombre obligatorio.")
        return
    contact = input("Contacto: ").strip()
    phone = input("Teléfono: ").strip()
    email = input("Email: ").strip()
    addr = input("Dirección: ").strip()

    try:
        sid = Supplier.create(name, contact, phone, email, addr)
        print(f"✅ Proveedor creado (ID: {sid})")
    except Exception as e:
        print(f"❌ Error: {e}")
    pause()

def vincular_proveedor_a_producto():
    # Reutiliza búsqueda
    resultados = get_product_by_search()
    if not resultados:
        print("❌ Busca un producto primero.")
        pause()
        return
    pid = resultados[0]['product_id']
    if len(resultados) > 1:
        print("Selecciona producto:")
        for p in resultados:
            print(f"{p['product_id']}. {p['name']}")
        try:
            pid = int(input("ID: "))
        except:
            return

    proveedores = Supplier.get_all()
    if not proveedores:
        print("❌ No hay proveedores. Crea uno primero.")
        pause()
        return

    print("Selecciona proveedor:")
    for p in proveedores:
        print(f"{p['supplier_id']}. {p['name']}")
    try:
        sid = int(input("ID del proveedor: "))
        Supplier.link_to_product(pid, sid)
        print("✅ Vinculado.")
    except Exception as e:
        print(f"❌ Error: {e}")
    pause()

def listar_proveedores():
    proveedores = Supplier.get_all()
    if not proveedores:
        print("📭 No hay proveedores registrados.")
        pause()
        return

    table = [[p['supplier_id'], p['name'], p['contact_name'] or "—", p['phone'] or "—", p['email'] or "—"] for p in proveedores]
    print("\n📋 PROVEEDORES:")
    print(tabulate(table, headers=["ID", "Nombre", "Contacto", "Teléfono", "Email"], tablefmt="grid"))
    pause()

def ver_proveedores_de_producto():
    resultados = get_product_by_search()
    if not resultados:
        return
    pid = resultados[0]['product_id']
    if len(resultados) > 1:
        print("Selecciona producto:")
        for p in resultados:
            print(f"{p['product_id']}. {p['name']}")
        try:
            pid = int(input("ID: "))
        except:
            return

    import mysql.connector
    from config import DB_CONFIG
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT s.supplier_id, s.name, s.contact_name, s.phone
            FROM product_suppliers ps
            JOIN suppliers s ON ps.supplier_id = s.supplier_id
            WHERE ps.product_id = %s
        """, (pid,))
        proveedores = cursor.fetchall()

        if not proveedores:
            print("📭 Este producto no tiene proveedores asignados.")
        else:
            print(f"\n📞 Proveedores para {resultados[0]['name']}:")
            table = [[p['supplier_id'], p['name'], p['contact_name'] or "—", p['phone'] or "—"] for p in proveedores]
            print(tabulate(table, headers=["ID", "Nombre", "Contacto", "Teléfono"], tablefmt="grid"))
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        cursor.close()
        conn.close()
    pause()

def ver_inventario_completo():
    productos = Product.get_all()
    if not productos:
        print("📦 Inventario vacío.")
        pause()
        return

    table = [
        [
            p['product_id'],
            p['sku'],
            p['name'][:30],
            p['current_stock'],
            f"${p['price']:.2f}",
            p['reorder_point'],
            "🚨" if p['current_stock'] <= p['reorder_point'] and p['reorder_point'] > 0 else "✅"
        ]
        for p in productos
    ]
    print("\n📋 INVENTARIO COMPLETO:")
    print(tabulate(table, headers=["ID", "SKU", "Nombre", "Stock", "Precio", "Reorder", "Estado"], tablefmt="fancy_grid"))
    print(f"\n📌 Total productos: {len(productos)}")
    pause()

def ver_historial_hoy():
    today = datetime.date.today()
    import mysql.connector
    from config import DB_CONFIG
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT 
                sm.movement_id,
                p.name as product,
                sm.type,
                sm.quantity,
                sm.reason,
                s.name as supplier,
                sm.created_at
            FROM stock_movements sm
            JOIN products p ON sm.product_id = p.product_id
            LEFT JOIN suppliers s ON sm.supplier_id = s.supplier_id
            WHERE DATE(sm.created_at) = %s
            ORDER BY sm.created_at DESC
        """, (today,))
        movs = cursor.fetchall()

        if not movs:
            print(f"📭 Sin movimientos hoy ({today.strftime('%d/%m/%Y')}).")
            pause()
            return

        table = [
            [
                m['movement_id'],
                m['type'],
                m['product'][:25],
                m['quantity'],
                m['reason'][:20],
                m['supplier'][:15] if m['supplier'] else "—",
                m['created_at'].strftime("%H:%M")
            ]
            for m in movs
        ]
        print(f"\n📜 MOVIMIENTOS DE HOY — {today.strftime('%d/%m/%Y')}")
        print(tabulate(table, headers=["ID", "Tipo", "Producto", "Cant.", "Motivo", "Proveedor", "Hora"], tablefmt="grid"))
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        cursor.close()
        conn.close()
    pause()

def dashboard_reposicion():
    bajos = Product.get_low_stock()
    if not bajos:
        print("\n✅ ¡Excelente! Ningún producto está por debajo del punto de reposición.")
        pause()
        return

    print(f"\n🚨 {len(bajos)} PRODUCTOS REQUIEREN REPOSICIÓN:")
    table = [
        [
            p['sku'],
            p['name'][:35],
            p['current_stock'],
            p['reorder_point'],
            p['reorder_point'] - p['current_stock']  # faltante
        ]
        for p in bajos
    ]
    print(tabulate(table, headers=["SKU", "Producto", "Stock", "Reorder", "Faltante"], tablefmt="fancy_grid"))

    # Sugerir órdenes de compra
    print("\n📝 Sugerencia de órdenes:")
    for p in bajos:
        sugerido = max(0, p['reorder_point'] * 2 - p['current_stock'])  # Ej: reponer al doble del reorder
        print(f"  • {p['sku']}: Pedido sugerido = {sugerido} unidades")

    pause()

# ===== MENÚ PRINCIPAL (AMPLIADO) =====

def menu_principal():
    while True:
        clear_screen()
        print("🏪 GESTOR DE INVENTARIO — SUPERMERCADO")
        print("="*60)
        print("📅 Fecha: " + datetime.datetime.now().strftime("%A, %d de %B de %Y"))
        print("-"*60)
        
        # Resumen rápido
        try:
            import mysql.connector
            from config import DB_CONFIG
            conn = mysql.connector.connect(**DB_CONFIG)
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM products")
            total_prod = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM products WHERE current_stock <= reorder_point AND reorder_point > 0")
            bajo_stock = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM products WHERE current_stock = 0")
            agotados = cursor.fetchone()[0]
            
            cursor.execute("SELECT SUM(current_stock * price) FROM products")
            valor = cursor.fetchone()[0] or 0
            
            print(f" Productos: {total_prod} |  Bajo stock: {bajo_stock} |  Agotados: {agotados}")
            print(f" Valor inventario: ${valor:,.2f}")
        except Exception as e:
            print(f" Error al cargar resumen: {e}")
        finally:
            cursor.close()
            conn.close()

        print("-"*60)
        print("1.  Catálogo de productos")
        print("2.  Movimientos de stock")
        print("3. Proveedores")
        print("4. Dashboard de gestión")
        print("5.  Reportes")
        print("0.  Salir")
        print("="*60)

        opt = input("Selecciona una opción: ").strip()

        if opt == "1":
            menu_catalogo()
        elif opt == "2":
            menu_movimientos()
        elif opt == "3":
            menu_proveedores()
        elif opt == "4":
            menu_dashboard()
        elif opt == "5":
            print("\n REPORTES")
            print("1. Reporte diario")
            print("2. Productos con bajo stock")
            print("3. Inventario completo")
            rep_opt = input("Opción: ").strip()
            if rep_opt == "1":
                report_daily_summary()
                pause()
            elif rep_opt == "2":
                dashboard_reposicion()
            elif rep_opt == "3":
                ver_inventario_completo()
        elif opt == "0":
            print("\n ¡Gracias por usar el sistema! ¡Hasta mañana!")
            break
        else:
            print("Opción no válida.")
            pause()

if __name__ == "__main__":
    # Verificar conexión a DB al iniciar
    try:
        import mysql.connector
        from config import DB_CONFIG
        conn = mysql.connector.connect(**DB_CONFIG)
        conn.close()
        print(" Conexión a base de datos establecida.")
    except Exception as e:
        print(f"X Error de conexión a MySQL: {e}")
        print("Verifica config.py y que MySQL esté ejecutándose.")
        exit(1) 
