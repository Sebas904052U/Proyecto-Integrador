# Plan y resultados de pruebas

## 1. Objetivo de las pruebas

El objetivo de las pruebas es comprobar que el juego **Duelo de Vaqueros** funcione correctamente en sus diferentes modalidades y que responda de manera adecuada ante las acciones de los jugadores.

Se busca verificar el funcionamiento de las reglas del juego, las opciones del menú principal, la validación de las entradas y la comunicación entre los jugadores mediante sockets TCP. También se comprueba que el programa pueda manejar situaciones inesperadas, como una desconexión durante una partida, sin cerrarse de manera incorrecta.

## 2. Plan y resultados de pruebas

Para comprobar el funcionamiento del programa se establecieron diferentes casos de prueba. Cada uno permite verificar una función específica del juego y observar si el resultado obtenido corresponde con el comportamiento esperado.

| Caso | Tipo | Entradas | Resultado esperado | Resultado obtenido | ¿Pasa? |
|---|---|---|---|---|---|
| Victoria del jugador 1 | Funcional | El jugador 1 realiza las acciones necesarias para dejar al jugador 2 sin vidas. | El sistema debe reconocer que el jugador 1 ganó y mostrar el mensaje correspondiente. | El juego identifica correctamente al jugador 1 como ganador y muestra el resultado de la partida. | Sí |
| Victoria del jugador 2 | Funcional | El jugador 2 realiza las acciones necesarias para dejar al jugador 1 sin vidas. | El sistema debe reconocer que el jugador 2 ganó y finalizar la partida. | El programa detecta correctamente la victoria del jugador 2 y muestra el mensaje correspondiente. | Sí |
| Empate y muerte súbita | Funcional | Los dos jugadores pierden su última vida en la misma ronda. | El sistema debe activar la muerte súbita y continuar la partida con condiciones especiales. | El juego activa la muerte súbita, establece una vida y una bala para cada jugador y permite continuar el enfrentamiento. | Sí |
| Formato de entrada incorrecto | Validación | Se envía un mensaje de acción que contiene texto en lugar de un número válido. | El programa debe detectar que el mensaje no tiene el formato correcto y evitar que se procese como una jugada válida. | El sistema controla el mensaje incorrecto mediante el manejo de excepciones y muestra una advertencia. | Sí |
| Acción no permitida por las reglas | Validación | Un jugador intenta disparar cuando tiene cero balas disponibles. | El juego debe impedir el disparo y solicitar que el jugador recargue. | El programa no permite realizar el disparo y muestra el mensaje de que debe recargar. | Sí |
| Opción incorrecta en el menú | Funcional | El usuario presiona una tecla numérica que no corresponde a ninguna opción disponible. | El menú debe permanecer activo y evitar que se inicie una modalidad incorrecta. | El menú continúa en pantalla y no ejecuta una opción que no existe. | Sí |
| Entrada vacía | Validación | El usuario deja vacío el campo de dirección IP o el campo del puerto. | El sistema debe validar los campos y evitar iniciar una conexión con datos incompletos. | El programa solicita la dirección IP o muestra un mensaje indicando que el puerto no es válido. | Sí |
| Salir del juego | Funcional | El usuario selecciona la opción de salir o cierra la ventana del juego. | El programa debe finalizar correctamente y cerrar los recursos utilizados. | El juego ejecuta el cierre de la ventana, las conexiones de red y los recursos de Pygame. | Sí |
| Desconexión del cliente | Comunicación TCP | El cliente cierra el programa o pierde la conexión mientras se desarrolla una partida. | El servidor debe detectar que el otro jugador se desconectó y manejar la situación sin bloquearse. | El servidor detecta la desconexión, muestra el mensaje correspondiente y controla el cierre de la conexión. | Sí |

## 3. Manejo de errores

El juego incorpora diferentes validaciones y controles para evitar que las entradas incorrectas o los problemas de comunicación afecten el funcionamiento del programa.

Estas validaciones permiten informar al usuario cuando existe un problema y evitar que una acción no permitida continúe ejecutándose.

| Entrada o situación | Error posible | Cómo se maneja | Mensaje o respuesta |
|---|---|---|---|
| Puerto vacío o incorrecto | El usuario no escribe un puerto o introduce un valor fuera del rango permitido. | El programa comprueba que el puerto contenga números y que esté dentro del rango de 1 a 65535. | Puerto no válido (1-65535). |
| Dirección IP vacía | El usuario intenta conectarse sin escribir una dirección IP. | El sistema comprueba que el campo no esté vacío antes de iniciar la conexión. | Escribe la IP del servidor. |
| Acción incorrecta | El jugador selecciona una acción que no corresponde a las opciones disponibles. | La función de validación comprueba que la acción sea una de las opciones permitidas: 1, 2 o 3. | Acción no válida, elige solo entre 1, 2, 3. |
| Disparar sin balas | El jugador intenta disparar cuando no tiene munición disponible. | La función de validación comprueba la cantidad de balas antes de permitir el disparo. | No tienes balas, debes recargar. |
| Error al conectarse al servidor | El cliente no puede establecer una conexión con el servidor. | El programa controla los errores de conexión y evita continuar como si la conexión se hubiera realizado correctamente. | No se pudo conectar. |
| Mensaje recibido incorrecto | El servidor recibe información que no tiene el formato esperado. | Se utilizan excepciones para controlar errores de conversión o datos faltantes. | Mensaje inválido recibido. |
| Desconexión del cliente | El cliente termina la conexión durante el desarrollo de la partida. | El servidor detecta que la conexión se cerró y controla la situación para evitar que el juego continúe esperando información inexistente. | El otro jugador se desconectó. |
| Salida del programa | El usuario decide cerrar el juego durante su ejecución. | Se ejecutan las funciones encargadas de cerrar los sockets y finalizar Pygame. | El programa se cierra correctamente. |

## 4. Validación del funcionamiento de los sockets TCP

En el modo multijugador se utiliza el protocolo TCP para permitir la comunicación entre dos jugadores mediante una conexión de red.

El funcionamiento se divide en dos partes principales:

**Servidor:**
- Crea el socket que permite establecer la comunicación.
- Configura la dirección IP y el puerto que utilizará para recibir conexiones.
- Espera a que el cliente solicite conectarse.
- Recibe las acciones enviadas por el cliente.
- Procesa la información recibida y participa en el intercambio de resultados.
- Detecta cuando el cliente se desconecta.

**Cliente:**
- Introduce la dirección IP del servidor y el puerto correspondiente.
- Solicita establecer una conexión con el servidor.
- Envía las acciones realizadas durante la partida.
- Recibe la información necesaria para actualizar el estado del juego.
- Controla los errores que pueden presentarse durante la conexión.

Con estas pruebas se busca comprobar que los dos jugadores puedan intercambiar información y desarrollar una partida sin que la comunicación se interrumpa por errores de funcionamiento.

## 5. Resultados generales

Después de establecer los diferentes casos de prueba, se identificaron los principales comportamientos que debe cumplir el juego:

- El sistema reconoce correctamente cuando uno de los jugadores gana.
- Cuando ambos jugadores pierden su última vida en la misma ronda, se activa la muerte súbita.
- Las acciones de los jugadores se validan antes de ser procesadas.
- No se permite disparar cuando el jugador no tiene balas.
- El menú principal controla las opciones disponibles.
- Los campos de dirección IP y puerto cuentan con validaciones.
- Los sockets TCP permiten establecer la comunicación entre el servidor y el cliente.
- El programa contempla situaciones de desconexión y errores en los mensajes recibidos.
- Al salir del juego se realiza el cierre de los recursos utilizados.

## 6. Conclusión

El plan de pruebas permite evaluar las principales funcionalidades del proyecto **Duelo de Vaqueros**, tanto en el modo de juego como en la comunicación multijugador.

Las pruebas contemplan situaciones normales, como la victoria de un jugador, y situaciones especiales, como el empate que activa la muerte súbita. También permiten revisar las validaciones de las acciones, el funcionamiento del menú y el control de los datos ingresados por el usuario.

Por otra parte, el uso de sockets TCP permite desarrollar la modalidad multijugador mediante la comunicación entre un servidor y un cliente. El manejo de excepciones y la detección de desconexiones ayudan a controlar los problemas que pueden presentarse durante una partida.

En conclusión, el proyecto integra estructuras de programación, funciones, condicionales, ciclos, validaciones y comunicación mediante redes, cumpliendo con los principales objetivos planteados para el desarrollo del juego.
https://drive.google.com/file/d/1HHlbv5F1KSXrIhfLLs9_-rGGKz2wUsYq/view?usp=sharing
