from getpass import getpass
from models.conductores import registrar_conductor


print("\n--- REGISTRO DE CONDUCTOR | VÍA ---\n")

nombre = input("Nombre del conductor: ").strip()
usuario = input("Nombre de usuario: ").strip()
unidad = input("Nombre de la unidad: ").strip()

contrasena = getpass("Crea una contraseña: ")
confirmacion = getpass("Confirma la contraseña: ")

if not nombre or not usuario or not unidad or not contrasena:
    print("\nTodos los campos son obligatorios.")

elif contrasena != confirmacion:
    print("\nLas contraseñas no coinciden.")

else:
    resultado = registrar_conductor(
        nombre,
        usuario,
        contrasena,
        unidad
    )

    if resultado:
        print("\nConductor registrado correctamente.")
    else:
        print("\nNo se pudo registrar el conductor.")