# USO_DE_IA

### IA-01 · F3 · Script de despliegue con un parámetro faltante
- **Qué se le pidió a la IA:** el script `deploy.sh` para crear toda la infraestructura.
- **Qué propuso:** `az eventhubs eventhub create ... --retention-time 72` sin `--cleanup-policy`.
- **Qué estaba mal:** la versión actual de la API lo exige → el despliegue se cortó en el paso 4 (P-02). La IA escribió el comando según una versión anterior de la CLI.
- **Cómo se validó:** leyendo el mensaje de error, que nombra la propiedad faltante, y la ayuda `az eventhubs eventhub create --help`.
- **Qué se decidió (humano):** `Delete` y no `Compact`, por la naturaleza de los datos (eventos, no estado).
- **Aprendizaje:** el código de infraestructura generado por IA hay que ejecutarlo de verdad: un `bash -n` (que sí se hizo) solo valida sintaxis, no la API.

### IA-02 · F3 · Sufijo aleatorio no re-ejecutable
- **Qué propuso:** `SUFFIX=$RANDOM` para nombres únicos.
- **Qué estaba mal:** si el script falla a mitad de camino, re-ejecutarlo genera recursos duplicados con otro número (y costo).
- **Corrección:** mostrar el sufijo y re-ejecutar con `SUFFIX=<n>`. Mejor aún (v2): Terraform/Bicep, que guardan el estado.

### IA-03 · F3 · Alias de parámetro inventado por analogía
- **Qué propuso:** `az eventhubs namespace authorization-rule keys list ... -n databricks-listen`.
- **Qué estaba mal:** el alias `-n` no existe en ese subcomando (sí en `create`). La IA generalizó por analogía (P-04).
- **Cómo se validó:** `--help` del subcomando.
- **Qué se cambió en el proceso:** validar con `--help` todos los comandos restantes antes de volver a correr.

### IA-04 · F3 · IP equivocada para la regla de firewall
- **Qué propuso:** `MYIP=$(curl -s ifconfig.me)` dentro del script que corre en Cloud Shell.
- **Qué estaba mal:** devuelve la IP de Cloud Shell, no la del usuario (P-07).
- **Cómo se detectó:** revisión del script completo después de P-04, antes de ejecutar ese paso.
- **Corrección:** variable `MY_IP` explícita.

### IA-05 · F3 · Suponer que el usuario de Azure es un mail
- **Qué propuso:** usar `user.name` como mail de avisos.
- **Qué estaba mal:** en cuentas Microsoft personales viene con prefijo `live.com#` (P-08).
- **Cómo se detectó:** revisando la salida, no por un error.
- **Aprendizaje:** validar los datos que alimentan alertas; una alerta mal configurada da falsa seguridad.

### IA-06 · F3 · Supuesto sobre la API de progreso del stream
- **Qué propuso:** `sum(p.get("numInputRows", 0) for p in q.recentProgress)`.
- **Qué estaba mal:** en serverless el valor puede ser `None` (P-17). El código funcionaba en Spark clásico, no en el entorno real.
- **Cómo se validó:** error real del job + lectura del output de la tarea.

### IA-07 · F3 · El agente de IA del proyecto (no el asistente) se equivocó
- Ver P-21. Distinción importante para la entrevista: acá el error es del **producto de IA que construimos**, no de la IA que ayudó a escribir código. Se trató igual: reproducir, corregir la herramienta, agregar caso de evaluación.

### IA-08 · F5 · Un runbook escrito "de memoria" con una variable que no existía
- **Qué pasó:** el runbook INC-04 lo redactó la IA y usaba `$KV`, cuando `.env.azure` define `KEYVAULT`. Nadie lo había ejecutado nunca.
- **Cómo se detectó:** al seguirlo al pie de la letra en el simulacro: `--vault-name: expected one argument` (P-29).
- **Regla que me quedo:** todo comando que escribe una IA en un runbook se ejecuta al menos una vez antes de darlo por bueno.

### IA-09 · F5 · Un `and` de Python que cambió el significado de un parámetro
- **Qué pasó:** al agregar `--drift v2`, la IA dejó `drift = a.drift and prv == "PRV03"`. En Python eso devuelve `True`, no `"v2"`, y el archivo salió con el drift viejo (P-30).
- **Cómo se detectó:** mirando el CSV real en el portal antes de seguir. Se ve en la captura `f5_19`.
- **Regla:** después de generar datos de prueba, abrir el dato real. No alcanza con que el script haya terminado sin error.

### IA-10 · F7 · Link del dashboard con la ruta equivocada
- **Qué pasó:** el script imprimía `/sql/dashboardsv3/<id>/published` (tomado de la guía) y en este workspace daba *Page not found*. La ruta que funciona es `/dashboardsv3/<id>/published`.
- **Regla:** los links que genera la IA se abren antes de compartirlos.

### IA-11 · F7 · Un gráfico técnicamente correcto pero engañoso
- **Qué pasó:** la primera versión del dashboard tenía "venta por hora". Los datos eran reales, pero el simulador corrió en ráfagas durante 3 horas, así que la línea mostraba una caída que en el negocio nunca pasó.
- **Decisión (mía, no de la IA):** sacarlo y reemplazarlo por "venta por formato de tienda". Que la IA proponga un gráfico no significa que cuente la verdad.

### Cómo trabajé con IA en este proyecto (resumen honesto)
- **La IA escribió:** la mayor parte del código inicial, los scripts de infraestructura, los diagramas como código y los borradores de la documentación.
- **Yo decidí y verifiqué:** qué construir y por qué, el presupuesto, qué se borraba y cuándo. Ejecuté todo en Azure real y miré cada resultado (capturas). Cuando algo no cerraba, pedí la causa raíz en vez del parche.
- **11 veces la IA se equivocó** (IA-01 a IA-11) y quedó registrado cómo se detectó. Ese registro vale tanto como el código: muestra que sé revisar lo que produce una IA.
