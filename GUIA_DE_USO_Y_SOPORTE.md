# Guía de Uso y Soporte — Monitor de Perfiles (Brave)

**Versión:** `v1.0.0`  
**Archivo principal:** `MonitorPerfiles.exe` (portable, no requiere instalación)

---

## 1. ¿Para qué sirve?

**Monitor de Perfiles** es una herramienta liviana para Windows diseñada para ordenar y supervisar tus perfiles de **Brave** desde una sola ventana minimalista (y una burbuja flotante cuando lo minimizas).

En lugar de buscar entre decenas de íconos iguales de Brave en la barra de tareas para ver en qué perfil entró una consulta, el Monitor te muestra todos tus perfiles por nombre, te avisa con sonido y notificación apenas llega un mensaje nuevo, y te lleva directo a esa ventana con **1 clic**.

---

## 2. Seguridad: ¿Qué NO toca ni hace este programa?

Para tu total tranquilidad respecto a tus cuentas de Facebook, Marketplace y correos:

* **NO inicia sesión ni te pide contraseñas** de Facebook, Messenger, Gmail ni Brave.
* **NO lee tus mensajes, contraseñas guardadas, cookies ni historial** de navegación.
* **NO instala extensiones** dentro de Brave ni modifica las páginas de Facebook.
* **NO usa bots ni automatizaciones sobre Facebook** → **0% riesgo de bloqueos o checkpoints** (para Facebook sigues usando tu Brave normal de siempre).
* **NO sube ni envía tus datos personales a internet.** La única consulta externa que hace es revisar en GitHub si existe una nueva versión del programa para actualizarlo.

---

## 3. ¿Qué SÍ hace exactamente?

1. **Lee los nombres de tus perfiles de Brave** directamente desde tu PC (para mostrarte *Fer Massaccesi*, *Romina Bustos*, etc. en vez de íconos iguales).
2. **Vigila el título de las ventanas abiertas o minimizadas de Brave** en Windows cada 1,5 segundos. Cuando una ventana cambia a `(1) Facebook`, `(2) Messenger`, `(1) WhatsApp` o sube el contador de Gmail (`Recibidos (6.068)` → `6.069`), detecta la novedad y te avisa.
3. **Te permite saltar, minimizar, abrir o cerrar ventanas de Brave** con un clic desde una sola lista ordenada.
4. **Guarda tus preferencias locales** (favoritos, alias, notas y posición de la burbuja) en un archivo llamado `monitor_config.json` en la misma carpeta del programa.

---

## 4. Cómo usarlo paso a paso

### Pestañas superiores
* **`Alertas`:** Muestra únicamente los perfiles que tienen consultas o avisos sin atender.
* **`Abiertos`:** Muestra todos los perfiles de Brave que tienes abiertos o minimizados en este momento.
* **`Todos`:** Lista todos tus perfiles de Brave (abiertos y cerrados) para que puedas abrir cualquiera con 1 clic en **`Abrir`**.
* **`Historial`:** Muestra el registro con hora de los últimos avisos que entraron en la sesión (al hacer clic en cualquiera, te lleva directo a ese perfil).
* **`Buscar perfil...`:** Filtra al instante por nombre de perfil, alias, nota o título de pestaña.

### Acciones sobre cada perfil
* **Clic izquierdo en un perfil abierto:** Trae esa ventana de Brave al frente al instante y marca el aviso como visto.
* **Botón `–`:** Minimiza esa ventana de Brave.
* **Botón `Abrir` (o doble clic en un perfil cerrado):** Abre ese perfil exacto en Brave.
* **Clic derecho en cualquier perfil:** Abre el menú rápido:
  * **Traer al frente / Minimizar / Cerrar ventana** (en perfiles abiertos).
  * **Marcar como favorito `★`:** Deja ese perfil siempre primero arriba en la lista.
  * **Renombrar alias:** Le pone un nombre personalizado dentro del Monitor (sin modificar nada en Brave).
  * **Editar nota:** Guarda una nota rápida visible debajo del nombre (por ejemplo, qué producto vende ese perfil).

### Burbuja flotante (`B`) y atajo rápido
* Al **minimizar (`_`)** o tocar la **`×`** de la ventana, el Monitor se oculta y aparece una **burbuja flotante (`B`)** en la esquina inferior derecha.
* **Sin avisos:** Se ve limpia (solo la **`B`**).
* **Con avisos nuevos:** Se ilumina en rojo y muestra el **número de perfiles con notificación** (`1`, `2`, `3`...) en la esquina superior derecha.
* **1 clic en la burbuja:** Abre el Monitor al instante.
* **Arrastrar la burbuja:** Puedes moverla a cualquier lugar de la pantalla (recuerda esa posición).
* **Atajo de teclado global:** Presiona **`Ctrl + Alt + P`** desde cualquier programa para mostrar u ocultar el Monitor al instante.

### Botones de la barra inferior
*(Blanco = activado · Oscuro = desactivado)*
* **`Fijo`:** Mantiene la ventana del Monitor siempre visible encima de otros programas.
* **`Sonido`:** Activa o silencia el sonido cuando entra un aviso nuevo.
* **`Sin vacíos`:** Oculta de `Todos` los perfiles genéricos vacíos (`Perfil 1`, `Tu Brave`) para mantener la lista limpia.
* **`Auto`:** Hace que el Monitor se abra automáticamente cada vez que prendes la computadora.
* **`Recargar`:** Vuelve a leer los perfiles de Brave (útil si creaste, renombraste o borraste un perfil mientras el Monitor ya estaba abierto) y revisa si hay actualizaciones.

---

## 5. Cómo cerrar el programa por completo

Tocar la **`×`** de arriba solo oculta el Monitor a la burbuja / bandeja del reloj para que siga avisándote.  
Para cerrarlo por completo:
* Haz **clic derecho en la burbuja (`B`)** → **`Salir`**, o
* Haz **clic derecho en su ícono junto al reloj de Windows** (esquina inferior derecha) → **`Salir`**.

---

## 6. Actualizaciones automáticas

Cuando haya una nueva versión disponible, aparecerá una barra azul arriba dentro del Monitor:  
**`Nueva versión vX.X.X disponible · Actualizar`**

Solo haz clic en **`Actualizar`**: el programa descarga la nueva versión, se reemplaza y se reinicia solo en unos segundos. **Tus favoritos, alias, notas y posición de la burbuja no se pierden** porque se conservan en `monitor_config.json`.

---

## 7. Preguntas frecuentes

* **¿Avisa de consultas si el perfil de Brave está cerrado?**  
  No. Para recibir avisos en vivo sin riesgo en Facebook, el perfil debe estar abierto (puede estar minimizado) y preferentemente parado en la pestaña de **Facebook** o **Messenger** para que Brave actualice el contador `(1)` en el título de la ventana.
* **¿Qué pasa si Windows muestra *"Windows protegió su PC"* la primera vez que lo abro?**  
  Es normal en programas propios hechos a medida sin firma comercial. Solo haz clic en **`Más información`** → **`Ejecutar de todas formas`**. Solo lo pide la primera vez.
* **¿Dónde guardo el archivo `MonitorPerfiles.exe`?**  
  Conviene dejarlo dentro de una carpeta fija (por ejemplo `Documentos\MonitorPerfiles\MonitorPerfiles.exe`) para que su archivo de configuración `monitor_config.json` quede siempre junto a él y el inicio automático (`Auto`) funcione siempre desde la misma ruta.
