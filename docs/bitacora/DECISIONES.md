# DECISIONES

### D-01 · 2026-12-05 · Ejecutar primero en la cuenta de GitHub de pruebas
- **Contexto:** hay dos cuentas (pruebas y portafolio). La ejecución va a generar commits de arreglos e intentos.
- **Opciones:** (1) directo en portafolio; (2) **pruebas y después pasar limpio a portafolio**.
- **Decisión:** (2). El historial de la ejecución real queda como evidencia en pruebas; al portafolio llega el proyecto terminado.

### D-02 · 2026-12-05 · Activar el trial de Databricks hoy
- **Contexto:** el trial dura 14 días desde la creación del workspace. F2 (local) está terminada y testeada.
- **Decisión:** crear el workspace hoy y planificar los proyectos 2, 4 y 10 dentro de la ventana.

### D-03 · 2026-12-05 · Regiones por servicio con alternativas
- **Contexto:** tres rechazos por capacidad en un día (Azure SQL en eastus2, eastus y westus2; VM B2ms en eastus2).
- **Decisión:** cada servicio tiene región primaria y alternativas en el script. Resultado: storage, Event Hubs, Key Vault y Databricks en East US 2; Azure SQL en Central US; VM según disponibilidad.
- **Costo de la decisión:** tráfico entre regiones (mínimo) y algo más de complejidad en el script.

### D-04 · 2026-12-05 · Tope de 10 USD por proyecto con borrado automático
- **Pedido:** máximo 10 USD por proyecto, que la factura no siga subiendo.
- **Hecho clave:** en pay-as-you-go Azure **no corta** el servicio al llegar a un monto; un presupuesto solo avisa.
- **Opciones:** (1) solo avisos por mail; (2) **avisos + Action Group → runbook de Automation que borra el resource group**; (3) revisar a mano todos los días.
- **Decisión:** (2), con `infra/azure/budget_guard.sh` reutilizable en todos los proyectos. Scope = resource group del proyecto (no la suscripción) para que el gasto de proyectos anteriores no dispare el borrado.
- **Limitación aceptada:** el costo se actualiza cada 8-24 h → es red de seguridad, no corte instantáneo.
