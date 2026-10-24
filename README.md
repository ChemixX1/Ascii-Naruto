# Ascii Naruto

Una animación hecha en Python que dibuja las escenas con letras, números y signos de colores. La cámara se acerca al ojo de Madara, atraviesa el Valle del Fin y llega al ojo de Itachi. La secuencia dura 39 segundos y se repite automáticamente.

Para abrirla en Windows, haz doble clic en `INICIAR.cmd`. También puedes ejecutar este comando desde la carpeta del proyecto:

```powershell
python iniciar.py
```

Necesitas Python 3.12 o superior con Tkinter. En Windows, asegúrate de incluir la opción Tcl/Tk al instalar Python. Instala NumPy y Pillow con:

```powershell
python -m pip install -r requirements.txt
```

Si falta alguna dependencia, el lanzador te indicará qué instalar. Una vez preparado, el proyecto funciona sin internet.

La ventana muestra solo la animación. Puedes mover el puntero sobre ella para cambiar suavemente la perspectiva y usar estos controles:

| Tecla | Acción |
| --- | --- |
| Espacio | Pausar o continuar |
| R | Volver al inicio y reproducir |
| 1 / 2 / 3 | Ir a Madara, al iris o al valle |
| 4 / 5 / 6 / 7 | Ir al ojo de Itachi, al giro, al derrame o a la escena final |
| ← / → | Retroceder o avanzar un segundo |
| F o F11 | Alternar pantalla completa |
| Esc | Salir de pantalla completa |
