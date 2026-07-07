# Sistema Multicanal de Gestión de Solicitudes

Pipeline en Python que captura automáticamente las solicitudes recibidas por **Email, WhatsApp y Microsoft Teams**, las clasifica por categoría y prioridad, las centraliza en una base de datos maestra sin duplicados, y las expone en un dashboard web con filtros, exportación y actualización en tiempo real.

🌐 **Demo en producción**: [solicitudesmulticanal-production.up.railway.app](https://solicitudesmulticanal-production.up.railway.app/) (desplegado en Railway, captura Email y WhatsApp en vivo 24/7)

## Tabla de contenido

- [Arquitectura](#arquitectura)
- [Características](#características)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Requisitos previos](#requisitos-previos)
- [Instalación](#instalación)
- [Configuración](#configuración)
- [Uso](#uso)
- [Reglas de clasificación](#reglas-de-clasificación)
- [Base de datos](#base-de-datos)
- [Dashboard](#dashboard)
- [Integración con WhatsApp (Twilio Sandbox)](#integración-con-whatsapp-twilio-sandbox)
- [Despliegue en Railway](#despliegue-en-railway)
- [Solución de problemas](#solución-de-problemas)
- [Estado del proyecto y pendientes](#estado-del-proyecto-y-pendientes)

## Arquitectura

```
                    ┌─────────────────┐
   Email (IMAP)  →  │                 │
   Gmail / M365      │                 │
                     │   main.py /     │      ┌──────────────┐      ┌───────────────┐
   WhatsApp       →  │  dashboard/     │  →   │ classifier.py│  →   │    db.py      │
   (webhook Twilio)   │   app.py        │      │  (reglas)    │      │  (SQLite,     │
                     │  (orquestador)  │      └──────────────┘      │  dedup)       │
   Teams          →  │                 │                            └───────┬───────┘
   (webhook Bot)      │                 │                                    │
                     └─────────────────┘                                    ▼
                                                                    ┌─────────────────┐
                                                                    │  Dashboard web   │
                                                                    │ (Flask + Chart.js)│
                                                                    └─────────────────┘
```

- **Captura**: cada canal tiene un conector independiente en `ingestion/` que normaliza el mensaje a un formato común (`canal`, `remitente`, `asunto`, `contenido`, `id_externo`, etc.).
- **Clasificación**: `classifier.py` aplica reglas por palabras clave (regex) para asignar categoría y prioridad a cada solicitud.
- **Centralización**: `db.py` inserta cada solicitud en una base de datos SQLite única, evitando duplicados mediante el `id_externo` propio de cada canal.
- **Visualización**: `dashboard/app.py` sirve un panel web con gráficos, tabla filtrable y exportación a CSV, además de correr en segundo plano la captura periódica de correo y la reclasificación automática.

## Características

| Función | Detalle |
|---|---|
| Captura automática | IMAP (polling cada 60s) para Email; webhooks en tiempo real para WhatsApp y Teams |
| Clasificación automática | 5 categorías de negocio y 2 niveles de prioridad, por reglas de palabras clave |
| Deduplicación | Por `id_externo` + `canal`, evita reprocesar el mismo mensaje |
| Base de datos maestra | SQLite (`solicitudes_master.db`), con ruta absoluta fija para evitar bases de datos duplicadas |
| Dashboard | Gráficos por canal/categoría, tabla de últimas solicitudes, filtros en vivo, exportación CSV, auto-actualización cada 20s |
| Reclasificación | Hilo en segundo plano que reintenta clasificar cada 5 min las solicitudes que quedaron en `sin_clasificar` |
| Extensible a LLM | Gancho preparado en `classifier.py` para reemplazar/complementar las reglas con un modelo de lenguaje (Claude) |

## Estructura del proyecto

```
multicanal_pipeline/
├── main.py                      # Orquestador: ciclo de polling IMAP + clasificación + guardado
├── db.py                        # Acceso a la base de datos maestra (SQLite)
├── classifier.py                # Reglas de clasificación por categoría y prioridad
├── reclasificar.py              # Script para reclasificar solicitudes ya guardadas
├── test_imap_connection.py      # Prueba aislada de conexión IMAP (sin tocar la BD)
├── requirements.txt
├── .env.example                 # Plantilla de variables de entorno (sin credenciales reales)
├── .gitignore
├── ingestion/
│   ├── imap_connector.py        # Captura de correo vía IMAP (Gmail / Outlook / M365)
│   ├── whatsapp_connector.py    # Normaliza webhooks de WhatsApp (Meta Cloud API / Twilio)
│   └── teams_connector.py       # Normaliza webhooks/polling de Microsoft Teams
├── dashboard/
│   ├── app.py                   # Servidor Flask: panel web + webhooks + hilos en segundo plano
│   └── templates/
│       └── index.html           # Interfaz del dashboard (Bootstrap + Chart.js)
├── docs/
│   └── Guia_Demo_Sistema_Multicanal.docx   # Guía paso a paso para levantar una demo
└── Procfile                     # Comando de arranque para Railway (gunicorn)
```

## Requisitos previos

- Python 3.12+
- Una cuenta de Gmail (o Microsoft 365) con **verificación en dos pasos activa**, para generar una contraseña de aplicación
- (Opcional, para WhatsApp) Cuenta de [Twilio](https://www.twilio.com/try-twilio) con el WhatsApp Sandbox activado
- (Opcional, para exponer el webhook de WhatsApp a internet en desarrollo local) [ngrok](https://ngrok.com/download)

## Instalación

```powershell
# 1. Clonar el repositorio
git clone https://github.com/nello27/solicitudes_multicanal.git
cd solicitudes_multicanal

# 2. Crear y activar entorno virtual
python -m venv venv
venv\Scripts\activate

# 3. Instalar dependencias
pip install -r requirements.txt
```

## Configuración

1. Copia la plantilla de variables de entorno:
   ```powershell
   copy .env.example .env
   ```
2. Edita `.env` con tus credenciales reales:

   ```dotenv
   GMAIL_IMAP_USER=tu_correo@gmail.com
   GMAIL_IMAP_PASSWORD=contraseña_de_aplicacion_16_caracteres
   # GMAIL_IMAP_HOST=imap.gmail.com      (opcional, ya es el default)
   # GMAIL_IMAP_PORT=993                  (opcional, ya es el default)

   MS365_IMAP_USER=tu_correo@tuempresa.com
   MS365_IMAP_PASSWORD=contraseña_de_aplicacion
   # MS365_IMAP_HOST=outlook.office365.com
   # MS365_IMAP_PORT=993

   # Opcionales, controlan los hilos en segundo plano del dashboard
   INTERVALO_POLLING_SEGUNDOS=60
   INTERVALO_RECLASIFICACION_SEGUNDOS=300
   ```

   > **Importante**: usa una **contraseña de aplicación**, nunca tu contraseña normal de la cuenta.
   > - Gmail: actívala en [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) (requiere verificación en 2 pasos).
   > - Microsoft 365: requiere que el administrador del tenant habilite IMAP y autenticación con contraseña de aplicación.

   Si solo vas a usar una de las dos cuentas (Gmail o M365), deja las variables de la otra comentadas o vacías — el sistema omite automáticamente la cuenta que no esté configurada.

3. `.env` está excluido en `.gitignore` — nunca se sube al repositorio.

## Uso

### Levantar el sistema completo (recomendado)

```powershell
cd dashboard
..\venv\Scripts\python.exe app.py
```

Esto levanta en un solo proceso:
- El **panel web** en `http://localhost:5000`
- **Captura automática de correo** por IMAP cada 60 segundos (hilo en segundo plano)
- **Reclasificación automática** cada 5 minutos de las solicitudes en `sin_clasificar` (hilo en segundo plano)
- Los **endpoints de webhook** (`/webhook/whatsapp`, `/webhook/teams`) listos para recibir mensajes en tiempo real

### Ejecutar solo un ciclo de captura de correo (sin dashboard)

```powershell
venv\Scripts\python.exe main.py
```

### Probar la conexión IMAP de forma aislada

```powershell
venv\Scripts\python.exe test_imap_connection.py
```

Hace login a cada cuenta configurada en `.env` y reporta cuántos correos no leídos encuentra, sin tocar la base de datos ni el clasificador.

### Reclasificar solicitudes manualmente

Útil después de modificar las reglas en `classifier.py` (el proceso del dashboard no recarga el código en caliente — hay que reiniciarlo para tomar reglas nuevas):

```powershell
venv\Scripts\python.exe reclasificar.py                 # solo las que están en "sin_clasificar"
venv\Scripts\python.exe reclasificar.py --categoria X    # solo una categoría específica
venv\Scripts\python.exe reclasificar.py --todas          # todas las solicitudes de la base de datos
```

## Reglas de clasificación

`classifier.py` clasifica cada solicitud combinando **asunto + contenido**, en dos pasos:

1. **Categoría**: recorre `REGLAS_CATEGORIA` en orden y asigna la primera categoría cuyas expresiones regulares matcheen el texto (en minúsculas). Si ninguna matchea, la categoría queda en `sin_clasificar`.

   | Categoría | Ejemplos de palabras clave |
   |---|---|
   | `soporte_tecnico` | error, no funciona, falla, caído, bug, lento, bloqueado, crash |
   | `facturacion` | factura, pago, cobro, nota crédito, transferencia, reembolso |
   | `solicitud_informacion` | información, consulta, duda, cómo, guía, manual, tutorial |
   | `queja_reclamo` | queja, reclamo, mal servicio, insatisfecho, cancelar, exijo |
   | `nuevo_requerimiento` | solicito, necesito, requiero, mejora, implementar, integración |

2. **Prioridad**: `alta` si el texto contiene palabras de urgencia (`urgente`, `inmediato`, `crítico`, `caído en producción`); en caso contrario, `media`.

   > Nota: actualmente el clasificador nunca asigna prioridad `baja` — solo distingue entre `alta` y `media`.

Existe además un gancho preparado (`clasificar_con_llm`) para reemplazar o complementar las reglas con un modelo de lenguaje (Claude) cuando el volumen o la ambigüedad del texto lo justifique; hoy lanza `NotImplementedError` y el sistema cae automáticamente al clasificador por reglas.

## Base de datos

SQLite como motor para el prototipo (`solicitudes_master.db`, en la raíz del proyecto). La ruta se resuelve de forma **absoluta** respecto a `db.py`, para garantizar que tanto `main.py` como `dashboard/app.py` lean y escriban siempre el mismo archivo, sin importar desde qué directorio se ejecuten.

**Esquema** (tabla `solicitudes`):

| Columna | Descripción |
|---|---|
| `id` | Autoincremental |
| `canal` | `email` \| `teams` \| `whatsapp` |
| `origen_detalle` | Cuenta de correo, canal de Teams, o proveedor de WhatsApp |
| `remitente` | Quién envió el mensaje |
| `fecha_recibido` | Fecha original del mensaje en el sistema de origen |
| `asunto` / `contenido` | Texto del mensaje |
| `categoria` / `prioridad` | Resultado de la clasificación |
| `estado` | `nuevo` (por defecto) \| `en_proceso` \| `resuelto` |
| `id_externo` | ID original del mensaje en el canal de origen — clave de deduplicación |
| `metadata_json` | Información adicional específica del canal |
| `fecha_procesado` | Timestamp de inserción en la base de datos maestra |

La deduplicación se hace verificando `id_externo` + `canal` **antes de insertar** (`existe_id_externo` en `db.py`), por lo que reprocesar el mismo mensaje (por ejemplo, si se reenvía un webhook) no genera filas repetidas.

> En producción se recomienda migrar a PostgreSQL, manteniendo el mismo esquema y cambiando únicamente el driver de conexión en `db.py`.

## Dashboard

Accesible en `http://localhost:5000` una vez levantado `dashboard/app.py`.

- **Gráficos**: solicitudes por canal (dona) y por categoría (barras), con datos en vivo desde `/api/resumen`.
- **Tabla de últimas solicitudes**: canal, remitente, fecha, categoría, prioridad y estado.
- **Filtros**: por canal, categoría, prioridad y estado — se aplican en el navegador sin recargar la página, y se auto-completan con los valores presentes en los datos.
- **Exportar CSV**: botón que descarga (respetando los filtros activos) todas las solicitudes que coincidan, no solo las visibles en pantalla. Incluye BOM UTF-8 para que Excel muestre bien tildes y ñ.
- **Auto-actualización**: gráficos y tabla se refrescan solos cada 20 segundos (indicador "Actualizado: HH:MM:SS" en la barra superior).

### Endpoints disponibles

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Panel web |
| `GET` | `/api/resumen` | JSON con totales por canal y por categoría |
| `GET` | `/api/solicitudes` | JSON con las últimas 200 solicitudes |
| `GET` | `/api/exportar_csv` | Descarga CSV, admite `?canal=&categoria=&prioridad=&estado=` |
| `POST` | `/webhook/whatsapp` | Recibe mensajes entrantes de WhatsApp (Meta Cloud API o Twilio, autodetectado) |
| `POST` | `/webhook/teams` | Recibe mensajes entrantes de un Bot de Microsoft Teams |

## Integración con WhatsApp (Twilio Sandbox)

Para pruebas y demos se usa el **Sandbox de WhatsApp de Twilio** (gratuito, sin necesidad de una cuenta de WhatsApp Business verificada):

1. Crea una cuenta gratuita en [twilio.com/try-twilio](https://www.twilio.com/try-twilio).
2. En la consola: **Messaging → Try it out → Send a WhatsApp message**, y desde tu celular envía `join <código>` al número sandbox (`+1 415 523 8886`).
3. Como el servidor corre en `localhost`, expón el puerto 5000 a internet con ngrok:
   ```powershell
   ngrok http 5000
   ```
4. En la consola de Twilio, pestaña **Sandbox settings** → campo **"WHEN A MESSAGE COMES IN"** → pega `https://<tu-url-de-ngrok>.ngrok-free.app/webhook/whatsapp`, método `POST`, y guarda.
5. Envía un mensaje de WhatsApp al número sandbox — debería aparecer clasificado en el dashboard en segundos.

> La URL de ngrok cambia cada vez que se reinicia el túnel (plan gratuito), por lo que hay que repetir el paso 4 en cada sesión, salvo que se configure un dominio fijo de ngrok.

Ver `docs/Guia_Demo_Sistema_Multicanal.docx` para el paso a paso detallado con solución de problemas.

## Despliegue en Railway

El proyecto está preparado para desplegarse en [Railway](https://railway.app) como servicio de larga duración (no depende de que una PC local esté encendida, ni de ngrok). La demo en producción corre así.

### Cambios de código para producción

- **`Procfile`**: define el comando de arranque con `gunicorn` (servidor de producción) en vez del servidor de desarrollo de Flask:
  ```
  web: gunicorn --chdir dashboard app:app --bind 0.0.0.0:$PORT --workers 1 --worker-class gthread --threads 4 --timeout 120
  ```
  Se usa `--workers 1` a propósito: los hilos de polling IMAP y reclasificación arrancan al importar `dashboard/app.py`, así que con más de un worker se duplicarían (cada worker es un proceso separado con sus propios hilos). `--threads 4` permite que ese único worker atienda varias peticiones HTTP (dashboard + webhooks) de forma concurrente.
- **`dashboard/app.py`**: los hilos en segundo plano se inician a nivel de módulo (no dentro de `if __name__ == "__main__"`), para que también arranquen cuando gunicorn importa la app, no solo con `python app.py`. El puerto se toma de la variable de entorno `PORT` que Railway inyecta automáticamente.
- **`db.py`**: la ruta de la base de datos es configurable vía la variable de entorno `DB_PATH`, para poder apuntarla a un Volume persistente (ver abajo).

### Configuración en el panel de Railway

1. **New Project → Deploy from GitHub repo** → selecciona este repositorio. Railway detecta el `Procfile` automáticamente.
2. **Variables de entorno** (pestaña *Variables* del servicio) — las mismas que en `.env` local:
   ```
   GMAIL_IMAP_USER=tu_correo@gmail.com
   GMAIL_IMAP_PASSWORD=tu_contraseña_de_aplicacion
   INTERVALO_POLLING_SEGUNDOS=60
   INTERVALO_RECLASIFICACION_SEGUNDOS=300
   DB_PATH=/data/solicitudes_master.db
   ```
   (`PORT` la define Railway automáticamente, no hay que agregarla.)
3. **Volumen persistente** (pestaña *Settings → Volumes*): sin esto, el sistema de archivos del contenedor se reinicia en cada despliegue y se perdería toda la base de datos.
   - **Mount path**: `/data` — debe coincidir exactamente con la ruta usada en `DB_PATH`.
4. **Dominio público** (*Settings → Networking → Generate Domain*): Railway asigna una URL fija tipo `https://<proyecto>-production.up.railway.app`, a diferencia de ngrok esta URL no cambia entre despliegues.
5. Con el dominio ya generado, actualiza el webhook de WhatsApp en Twilio (**Sandbox settings → WHEN A MESSAGE COMES IN**) apuntando a:
   ```
   https://<tu-dominio>.up.railway.app/webhook/whatsapp
   ```

Cualquier `git push` a la rama `main` dispara un redeploy automático en Railway.

## Solución de problemas

| Problema | Causa probable / solución |
|---|---|
| `Address already in use` al levantar el dashboard | Quedó un proceso anterior en el puerto 5000. Revisa con `tasklist /FI "IMAGENAME eq python.exe"` y cierra el proceso con `taskkill /PID <numero> /F`. |
| Los mensajes de WhatsApp no llegan | Verifica que ngrok siga corriendo, que la URL en "Sandbox settings" de Twilio coincida exactamente con la URL actual de ngrok, y que termine en `/webhook/whatsapp` con método `POST`. |
| Error `63007` en Twilio ("could not find a Channel") | Confirma que estás usando la pestaña **Sandbox** (no "WhatsApp Senders", que requiere cuenta paga) y que ya enviaste `join <código>` desde tu WhatsApp. |
| Una solicitud queda en `sin_clasificar` | El hilo de reclasificación la reintenta cada 5 min. Si acabas de editar `classifier.py`, reinicia el dashboard — Python no recarga el código de un proceso ya corriendo. |
| Un correo nuevo no aparece | El sistema solo captura correos **no leídos**; si se lee antes de que el sistema lo revise, no se captura. Espera hasta ~80s (60s de polling + 20s de refresco del panel). |
| Login IMAP falla con la contraseña normal | Usa una contraseña de aplicación, no la contraseña de la cuenta — ver sección [Configuración](#configuración). |

## Estado del proyecto y pendientes

**Funcionando y probado con cuentas reales, en producción (Railway):**
- Captura de Email vía IMAP (Gmail)
- Captura de WhatsApp vía webhook (Twilio Sandbox)
- Clasificación por reglas, deduplicación, dashboard con filtros y exportación CSV
- Desplegado 24/7 en [solicitudesmulticanal-production.up.railway.app](https://solicitudesmulticanal-production.up.railway.app/), con base de datos persistente en un Volume de Railway

**Implementado, pendiente de prueba con credenciales reales:**
- Webhook de Microsoft Teams (`procesar_webhook_bot`) — requiere registrar un Bot en Azure Bot Service
- Captura de correo vía Microsoft Graph API / Gmail API (alternativa a IMAP) — hoy el proyecto usa únicamente IMAP por decisión de diseño

**Mejoras futuras identificadas:**
- Agregar nivel de prioridad `baja` al clasificador (hoy solo distingue `alta`/`media`)
- Gráfico de tendencias en el tiempo en el dashboard (hoy solo muestra conteos del momento)
- Endpoint para cambiar el `estado` de una solicitud (`nuevo` → `en_proceso` → `resuelto`) desde el dashboard
- Integrar `clasificar_con_llm` con la API de Claude para casos ambiguos que las reglas no cubran
- Migrar de SQLite a PostgreSQL para un entorno de producción con múltiples usuarios concurrentes
