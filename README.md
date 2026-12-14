# Monitor de Perfiles — Brave

Aplicación minimalista para Windows que monitorea tus perfiles de **Brave** sin extensiones, sin re-inicios de sesión y con 0% riesgo en Facebook.

## Funciones
- Detección automática de perfiles de Brave y ventanas abiertas/minimizadas.
- Avisos en vivo cuando entra un mensaje o correo nuevo (Facebook, Messenger, WhatsApp, Instagram, Gmail).
- Burbuja flotante arrastrable al minimizar, con contador rojo solo cuando hay notificaciones reales.
- Favoritos (`★`), alias personalizados, notas locales, historial de avisos, cierre de ventanas y arranque automático.
- Atajo global `Ctrl + Alt + P`.
- Auto-actualización automática en 1 clic desde **GitHub Releases**.

## Cómo publicar una nueva versión
1. Actualizar `APP_VERSION` en `monitor_perfiles.py` (ej. `"1.1.0"`).
2. Hacer commit y subir un tag con la nueva versión:
   ```bash
   git tag v1.1.0
   git push origin main --tags
   ```
3. GitHub Actions compilará automáticamente `MonitorPerfiles.exe` y publicará el Release. Al abrir el Monitor en cualquier PC, aparecerá el botón **Actualizar**.
