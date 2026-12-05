# 01 · Preparar cuentas y el entorno de trabajo

## Qué vas a tener al final
GitHub con el repo, un Codespace funcionando (tu "PC en la nube") y la suscripción de Azure lista con alerta de gasto.

## Por qué Codespaces y no tu PC
Tu PC tiene 4 GB de RAM: Spark local + SQL Server + Kafka necesitan ~6 GB. Un Codespace de **4 núcleos / 16 GB** corre todo. GitHub regala 120 horas-núcleo por mes en cuentas personales (≈30 h de una máquina de 4 núcleos) → apagalo cuando no lo uses.

## Paso 1 · Crear el repo desde este proyecto
1. Entrá a GitHub → **New repository** → nombre `andesretail-data-ai-engineering` → **Public** (es portafolio) → *Create*.
2. Subí el contenido de esta carpeta (o hacé *fork* del repo si ya está publicado).

> 🎤 **Entrevista:** "¿Por qué público?" → Porque es evidencia de trabajo. Ojo: jamás subir `.env` (el `.gitignore` ya lo excluye). GitHub además escanea secretos filtrados.

## Paso 2 · Abrir el Codespace con la máquina correcta
1. En el repo: **Code → Codespaces → ⋯ → New with options**.
2. *Machine type*: **4-core**. 2-core (8 GB) alcanza para todo menos SQL Server local.
3. Esperá a que abra VS Code en el navegador (1-2 min la primera vez).

⚠️ **Cuidado:** *Settings → Codespaces → Default idle timeout* = 30 min. Un Codespace olvidado prendido consume tus horas gratis.

## Paso 3 · Instalar dependencias
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
java -version     # Spark necesita Java 17. Si no está:
sudo apt-get update && sudo apt-get install -y openjdk-17-jre-headless
```
**Por qué un venv:** aísla las versiones de este proyecto. Sin él, instalar dbt para otro proyecto puede romper este.

💥 **Error común:** `JAVA_HOME is not set` / `Java gateway process exited` al usar PySpark → falta Java. Instalalo (comando de arriba) y reabrí la terminal.

## Paso 4 · Azure: suscripción y alerta de gasto
1. portal.azure.com → **Subscriptions** → verificá que la tuya diga *Pay-As-You-Go* (el trial de Databricks **no funciona** con suscripciones "Free Trial").
2. **Cost Management → Budgets → Add**: 10 USD/mes, alertas al 50%, 80% y 100% a tu mail.

![Presupuesto tope-10usd en el portal](../img/f6_02_portal_budget_tope_10usd.png)
*Portal → Resource group → Cost Management → Budgets: `tope-10usd` (alertas 50/80/100 % y borrado automático).*

💰 **Costo del laboratorio completo** (2-3 días de uso con todo apagado de noche): **≈ 3–6 USD** (Event Hubs ~0,72/día, VM ~0,08/h con auto-apagado, storage centavos, Azure SQL gratis, Databricks con DBUs del trial).

## Paso 5 · Registrar proveedores de recursos (una sola vez)
Cloud Shell (ícono `>_` arriba en el portal → **Bash**):
```bash
for p in Microsoft.Databricks Microsoft.EventHub Microsoft.Sql Microsoft.KeyVault Microsoft.Storage Microsoft.Compute; do
  az provider register --namespace $p; done
```
💥 **Error común:** `MissingSubscriptionRegistration: The subscription is not registered to use namespace 'Microsoft.Databricks'` → es justamente este paso.
