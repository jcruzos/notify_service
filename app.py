import os
import json
import time
import threading
import requests
import pystray
from PIL import Image, ImageDraw
from win11toast import toast

# --- Configuración ---
CONFIG_FILE = "config.json"
DEFAULT_CONFIG = {
    "api_url": "http://localhost:8000",
    "selected_profile": "glpi",
    "polling_interval_seconds": 5
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return DEFAULT_CONFIG.copy()

def save_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)

config = load_config()

# Variables globales
available_profiles = ["glpi", "help_desk", "soporte_central", "desarrollo"] # Default en caso que el API falle
running = True

# --- API e Interfaz ---

def fetch_profiles():
    global available_profiles
    try:
        url = f"{config['api_url']}/api/profiles"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            available_profiles = response.json()
    except Exception as e:
        print(f"No se pudieron cargar los perfiles desde API: {e}")

def change_profile(icon, item):
    config["selected_profile"] = str(item)
    save_config(config)
    print(f"Perfil cambiado a: {config['selected_profile']}")

def is_profile_selected(item):
    return config["selected_profile"] == str(item)

def generate_menu():
    # pystray necesita un MenuItem por cada perfil
    items = []
    # Título para indicar el perfil actual
    items.append(pystray.MenuItem(f"Perfil actual: {config['selected_profile']}", lambda: None, enabled=False))
    items.append(pystray.MenuItem("---", lambda: None))
    
    for p in available_profiles:
        items.append(pystray.MenuItem(
            p,
            change_profile,
            checked=lambda item, p=p: config["selected_profile"] == p,
            radio=True
        ))
    
    items.append(pystray.MenuItem("---", lambda: None))
    items.append(pystray.MenuItem("Salir", exit_app))
    return pystray.Menu(*items)

def exit_app(icon, item):
    global running
    running = False
    icon.stop()

# --- Hilo de Polling ---

def polling_worker():
    while running:
        try:
            profile = config["selected_profile"]
            url = f"{config['api_url']}/api/notifications/pending?profile={profile}"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                notifs = response.json()
                for n in notifs:
                    print(f"Nueva notificación: {n['title']}")
                    # Mostrar toast de Windows 11
                    toast(n["title"], n["message"])
                    
                    # Marcar como leída
                    mark_url = f"{config['api_url']}/api/notifications/{n['id']}/read"
                    requests.post(mark_url, timeout=5)
        except Exception as e:
            print(f"Error en polling: {e}")
            
        time.sleep(config["polling_interval_seconds"])

# --- Generación de ícono (Fallback si no hay uno real) ---
def create_image():
    # Genera un ícono básico si no tienes un .ico o .png a mano
    width = 64
    height = 64
    image = Image.new('RGB', (width, height), color=(30, 30, 30))
    dc = ImageDraw.Draw(image)
    dc.rectangle(
        (width // 4, height // 4, width * 3 // 4, height * 3 // 4),
        fill=(0, 150, 255)
    )
    return image

def setup_tray():
    fetch_profiles()
    icon_image = create_image() # Lo ideal es usar Image.open("icon.png")
    icon = pystray.Icon("NotifyService", icon_image, "Sistema de Notificaciones", menu=generate_menu())
    
    # Iniciar hilo de polling
    t = threading.Thread(target=polling_worker, daemon=True)
    t.start()
    
    # Iniciar pystray (esto bloquea el hilo principal)
    icon.run()

if __name__ == "__main__":
    setup_tray()
