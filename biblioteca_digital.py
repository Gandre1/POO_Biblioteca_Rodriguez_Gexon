import re
import json
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from pathlib import Path

# CONSTANTES
CATEGORIAS_PERMITIDAS = ["Ficción", "Técnico", "Ciencia", "Historia", "Arte"]
ISBN_REGEX = re.compile(r'^\d{3}-\d-\d{5}-\d{3}-\d$')
EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')
MULTA_POR_DIA = 500 # en pesos
PERIODO_PRESTAMO_DIAS = 14


class Libro:
    """Representa un libro con validación y operaciones de préstamo."""

    def __init__(self, isbn: str, titulo: str, autor: str, año_publicacion: int,
                 categoria: str, disponible: bool = True):
        # Validaciones
        if not ISBN_REGEX.match(isbn):
            raise ValueError(f"ISBN inválido (debe tener formato XXX-X-XXXXX-XXX-X): {isbn}")
        if not (1900 <= año_publicacion <= 2025):
            raise ValueError(f"Año de publicación fuera de rango: {año_publicacion}")
        if categoria not in CATEGORIAS_PERMITIDAS:
            raise ValueError(f"Categoría inválida: {categoria}")

        self.__isbn = isbn
        self.__titulo = titulo
        self.__autor = autor
        self.__año_publicacion = año_publicacion
        self.__categoria = categoria
        self.__disponible = bool(disponible)

    # Encapsulamiento: properties
    @property
    def isbn(self):
        return self.__isbn

    @property
    def titulo(self):
        return self.__titulo

    @property
    def autor(self):
        return self.__autor

    @property
    def año_publicacion(self):
        return self.__año_publicacion

    @property
    def categoria(self):
        return self.__categoria

    @property
    def disponible(self):
        return self.__disponible

    def prestar(self):
        """Marca como prestado. Devuelve True si tuvo éxito."""
        if not self.__disponible:
            return False
        self.__disponible = False
        return True

    def devolver(self):
        """Marca como disponible."""
        self.__disponible = True
        return True

    def dias_prestado(self, fecha_prestamo: datetime) -> int:
        """Calcula días transcurridos desde fecha_prestamo hasta ahora."""
        delta = datetime.now() - fecha_prestamo
        return max(0, delta.days)

    def to_dict(self) -> dict:
        return {
            "isbn": self.__isbn,
            "titulo": self.__titulo,
            "autor": self.__autor,
            "año_publicacion": self.__año_publicacion,
            "categoria": self.__categoria,
            "disponible": self.__disponible
        }

    def __str__(self):
        return f"{self.__titulo} ({self.__isbn}) - {self.__autor} [{self.__categoria}]"


class Usuario:
    """Usuario que puede pedir prestado hasta 3 libros."""

    _next_id = 1000

    def __init__(self, nombre: str, email: str, fecha_registro: datetime = None, uid: int = None):
        if not EMAIL_REGEX.match(email):
            raise ValueError(f"Email inválido: {email}")
        if uid is None:
            self.__id = Usuario._next_id
            Usuario._next_id += 1
        else:
            self.__id = int(uid)
            if uid >= Usuario._next_id:
                Usuario._next_id = int(uid) + 1

        self.__nombre = nombre
        self.__email = email
        self.__fecha_registro = fecha_registro or datetime.now()
        self.__prestados = [] # lista de ISBNs

    @property
    def id(self):
        return self.__id

    @property
    def nombre(self):
        return self.__nombre

    @property
    def email(self):
        return self.__email

    @property
    def fecha_registro(self):
        return self.__fecha_registro

    @property
    def prestados(self):
        return list(self.__prestados)

    def puede_prestar(self) -> bool:
        return len(self.__prestados) < 3

    def registrar_prestamo(self, isbn: str):
        if not self.puede_prestar():
            raise ValueError(f"Usuario {self.__nombre} (ID {self.__id}) alcanzó límite de préstamos (3).")
        self.__prestados.append(isbn)

    def registrar_devolucion(self, isbn: str):
        if isbn in self.__prestados:
            self.__prestados.remove(isbn)

    def to_dict(self) -> dict:
        return {
            "id": self.__id,
            "nombre": self.__nombre,
            "email": self.__email,
            "fecha_registro": self.__fecha_registro.isoformat(),
            "prestados": self.__prestados
        }

    def __str__(self):
        return f"{self.__nombre} (ID {self.__id})"


class Prestamo:
    """Representa un préstamo entre usuario y libro."""

    def __init__(self, usuario_id: int, isbn: str, fecha_prestamo: str, estado: str = "Activo"):
        # fecha_prestamo puede ser string ISO o datetime
        if isinstance(fecha_prestamo, str):
            self.fecha_prestamo = datetime.fromisoformat(fecha_prestamo)
        elif isinstance(fecha_prestamo, datetime):
            self.fecha_prestamo = fecha_prestamo
        else:
            raise ValueError("fecha_prestamo debe ser ISO string o datetime")

        self.usuario_id = int(usuario_id)
        self.isbn = isbn
        if estado not in ["Activo", "Devuelto", "Vencido"]:
            raise ValueError("Estado inválido en Prestamo")
        self.estado = estado

    def dias_transcurridos(self) -> int:
        return (datetime.now() - self.fecha_prestamo).days

    def fecha_vencimiento(self) -> datetime:
        return self.fecha_prestamo + timedelta(days=PERIODO_PRESTAMO_DIAS)

    def calcular_multa(self) -> int:
        """Calcula multa en pesos. $500 por día de retraso a partir del día 15."""
        dias = self.dias_transcurridos()
        exceso = max(0, dias - PERIODO_PRESTAMO_DIAS)
        return exceso * MULTA_POR_DIA

    def to_dict(self) -> dict:
        return {
            "usuario_id": self.usuario_id,
            "isbn": self.isbn,
            "fecha_prestamo": self.fecha_prestamo.isoformat(),
            "estado": self.estado
        }

    def __str__(self):
        return f"Prestamo: Usuario {self.usuario_id} - ISBN {self.isbn} ({self.estado})"


class Biblioteca:
    """Gestión de la biblioteca: carga, búsquedas, estadísticas y reporte."""

    def __init__(self):
        self.libros = {} # isbn -> Libro
        self.usuarios = {} # id -> Usuario
        self.prestamos = [] # lista de Prestamo

    def cargar_desde_json(self, ruta: str):
        ruta_p = Path(ruta)
        if not ruta_p.exists():
            raise FileNotFoundError(f"No se encontró el archivo: {ruta}")
        with ruta_p.open("r", encoding="utf-8") as f:
            data = json.load(f)

        # Cargar libros
        for lb in data.get("libros", []):
            libro = Libro(
                isbn=lb["isbn"],
                titulo=lb["titulo"],
                autor=lb["autor"],
                año_publicacion=int(lb["año_publicacion"]),
                categoria=lb["categoria"],
                disponible=lb.get("disponible", True)
            )
            self.libros[libro.isbn] = libro

        # Cargar usuarios
        for u in data.get("usuarios", []):
            fecha = None
            if "fecha_registro" in u and u["fecha_registro"]:
                fecha = datetime.fromisoformat(u["fecha_registro"])
            usuario = Usuario(nombre=u["nombre"], email=u["email"], fecha_registro=fecha, uid=int(u["id"]))
            self.usuarios[usuario.id] = usuario

        # Cargar prestamos
        for p in data.get("prestamos", []):
            prest = Prestamo(usuario_id=int(p["usuario_id"]), isbn=p["isbn"], fecha_prestamo=p["fecha_prestamo"], estado=p.get("estado","Activo"))
            self.prestamos.append(prest)
            # Sincronizar estados con libros y usuarios
            if prest.estado == "Activo":
                # marcar libro no disponible y registrar en usuario si todo existe
                libro = self.libros.get(prest.isbn)
                usuario = self.usuarios.get(prest.usuario_id)
                if libro and usuario:
                    libro.prestar()
                    try:
                        usuario.registrar_prestamo(prest.isbn)
                    except Exception:
                        pass

    def buscar(self, texto: str):
        """Búsqueda flexible por título, autor o ISBN (case-insensitive)."""
        texto = texto.lower().strip()
        resultados = []
        # buscar en libros
        for libro in self.libros.values():
            if texto in libro.titulo.lower() or texto in libro.autor.lower() or texto in libro.isbn.lower():
                resultados.append(libro)
        return resultados

    def estadisticas(self) -> dict:
        total_libros = len(self.libros)
        libros_prestados = sum(1 for l in self.libros.values() if not l.disponible)
        libros_disponibles = total_libros - libros_prestados
        usuarios_activos = len(self.usuarios)
        multas_pendientes = sum(p.calcular_multa() for p in self.prestamos if p.estado == "Vencido" or (p.estado=="Activo" and p.calcular_multa()>0))
        # Categoría más popular (por número de préstamos)
        categoria_counter = Counter()
        usuario_counter = Counter()
        for p in self.prestamos:
            if p.isbn in self.libros:
                categoria_counter[self.libros[p.isbn].categoria] += 1
            usuario_counter[p.usuario_id] += 1

        categoria_mas_popular = None
        if categoria_counter:
            categoria_mas_popular, cat_count = categoria_counter.most_common(1)[0]
        else:
            categoria_mas_popular, cat_count = None, 0

        usuario_mas_activo = None
        if usuario_counter:
            uid, ucount = usuario_counter.most_common(1)[0]
            u = self.usuarios.get(uid)
            usuario_mas_activo = f"{u.nombre} ({ucount} préstamos)" if u else f"ID {uid} ({ucount})"

        return {
            "total_libros": total_libros,
            "libros_prestados": libros_prestados,
            "libros_disponibles": libros_disponibles,
            "usuarios_activos": usuarios_activos,
            "multas_pendientes": multas_pendientes,
            "categoria_mas_popular": {"categoria": categoria_mas_popular, "prestamos": cat_count},
            "usuario_mas_activo": usuario_mas_activo
        }

    def exportar_reporte_mensual(self, carpeta_salida: str = ".", prefijo: str = "reporte_biblioteca"):
        stats = self.estadisticas()
        fecha = datetime.now().strftime("%Y%m%d")
        nombre = f"{prefijo}_{fecha}.txt"
        ruta = Path(carpeta_salida) / nombre
        with ruta.open("w", encoding="utf-8") as f:
            f.write("=== ESTADÍSTICAS DE BIBLIOTECA ===\n")
            f.write(f"Total de libros: {stats['total_libros']}\n")
            f.write(f"Libros prestados: {stats['libros_prestados']}\n")
            f.write(f"Libros disponibles: {stats['libros_disponibles']}\n")
            f.write(f"Usuarios activos: {stats['usuarios_activos']}\n")
            f.write(f"Multas pendientes: ${stats['multas_pendientes']:,}\n")
            if stats['categoria_mas_popular']['categoria']:
                f.write(f"Categoría más popular: {stats['categoria_mas_popular']['categoria']} ({stats['categoria_mas_popular']['prestamos']} préstamos)\n")
            else:
                f.write("Categoría más popular: N/A\n")
            f.write(f"Usuario más activo: {stats['usuario_mas_activo']}\n")
        return ruta

    # Operaciones útiles
    def prestar_libro(self, usuario_id: int, isbn: str) -> bool:
        libro = self.libros.get(isbn)
        usuario = self.usuarios.get(usuario_id)
        if not libro or not usuario:
            raise ValueError("Usuario o libro no encontrado.")
        if not usuario.puede_prestar():
            raise ValueError("Usuario alcanzó el número máximo de préstamos (3).")
        if not libro.disponible:
            raise ValueError("Libro no disponible.")
        # crear prestamo
        prest = Prestamo(usuario_id=usuario_id, isbn=isbn, fecha_prestamo=datetime.now().isoformat(), estado="Activo")
        self.prestamos.append(prest)
        libro.prestar()
        usuario.registrar_prestamo(isbn)
        return True

    def devolver_libro(self, usuario_id: int, isbn: str) -> bool:
        libro = self.libros.get(isbn)
        usuario = self.usuarios.get(usuario_id)
        if not libro or not usuario:
            raise ValueError("Usuario o libro no encontrado.")
        # buscar préstamo activo
        for p in self.prestamos:
            if p.usuario_id == usuario_id and p.isbn == isbn and p.estado == "Activo":
                p.estado = "Devuelto"
                libro.devolver()
                usuario.registrar_devolucion(isbn)
                return True
        raise ValueError("Préstamo activo no encontrado.")

    def guardar_como_json(self, ruta: str):
        data = {
            "libros": [l.to_dict() for l in self.libros.values()],
            "usuarios": [u.to_dict() for u in self.usuarios.values()],
            "prestamos": [p.to_dict() for p in self.prestamos]
        }
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


# -------------------------
# Script de demostración
# -------------------------
if __name__ == "__main__":
    print("Cargando datos desde 'datos_iniciales.json' ...")
    bib = Biblioteca()
    try:
        bib.cargar_desde_json("datos_iniciales.json")
    except FileNotFoundError:
        print("No se encontró 'datos_iniciales.json'. Asegúrate de colocarlo en la misma carpeta.")
        raise

    # Estadísticas y reporte
    stats = bib.estadisticas()
    print("\n=== ESTADÍSTICAS DE BIBLIOTECA ===")
    print(f"Total de libros: {stats['total_libros']}")
    print(f"Libros prestados: {stats['libros_prestados']}")
    print(f"Libros disponibles: {stats['libros_disponibles']}")
    print(f"Usuarios activos: {stats['usuarios_activos']}")
    print(f"Multas pendientes: ${stats['multas_pendientes']:,}")
    print(f"Categoría más popular: {stats['categoria_mas_popular']['categoria']} ({stats['categoria_mas_popular']['prestamos']} préstamos)")
    print(f"Usuario más activo: {stats['usuario_mas_activo']}")

    ruta_reporte = bib.exportar_reporte_mensual(".")
    print(f"\nReporte generado: {ruta_reporte}")

    # Ejemplo de operaciones adicionales (demostración)
    # Intentar prestar un libro y luego devolverlo (maneja excepciones)
    try:
        ejemplo_usuario = next(iter(bib.usuarios.keys()))
        ejemplo_isbn = next(iter(bib.libros.keys()))
        print(f"\nIntentando prestar ISBN {ejemplo_isbn} al usuario {ejemplo_usuario} ...")
        bib.prestar_libro(ejemplo_usuario, ejemplo_isbn)
        print("Préstamo realizado con éxito.")
    except Exception as e:
        print(f"No se pudo prestar: {e}")

    # Guardar estado actualizado (opcional)
    bib.guardar_como_json("datos_actualizados.json")
    print("Estado guardado en 'datos_actualizados.json'.")