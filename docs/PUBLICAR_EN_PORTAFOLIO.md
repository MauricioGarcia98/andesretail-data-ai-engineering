# Cómo pasar este repo a la cuenta de portafolio

El repo se construyó y se probó en la cuenta de pruebas (`MauricioGarcia98`). Esta es la checklist para publicarlo en la cuenta de portafolio.

## 1. Chequeo de datos sensibles (ya hecho el 2026-12-05)
- [x] Sin mails reales en el texto (`git grep -nI "gmail"` → solo el generador de clientes falsos y explicaciones con `<mi-mail>`).
- [x] Sin claves ni tokens: los secretos vivían en `.env.azure` (en `.gitignore`) y en Key Vault.
- [x] Capturas con mail, ID de suscripción y dueño tapados (`scripts/docs/mask_capturas.py`).
- [x] Los recursos de las capturas (workspace, storage, IP de la VM) **ya no existen**: se borraron en el teardown (A-013).
- [ ] Los GIFs crudos de la carpeta Descargas **NO** se suben: muestran el mail en la barra del portal. Usá los de `docs/gifs/`, que están armados desde capturas tapadas.

## 2. Opción A: historial completo
Muestra cómo se fue construyendo, commit a commit. **Ojo:** commits viejos tienen tu mail en `PROBLEMAS.md` (P-08, ya tapado en la versión actual). Si no querés que aparezca, usá la Opción B.
```bash
# en tu PC o en Codespaces, con la sesión de la cuenta de PORTAFOLIO
git clone https://github.com/MauricioGarcia98/andesretail-data-ai-engineering.git
cd andesretail-data-ai-engineering
# crear el repo vacío en la cuenta de portafolio (github.com/new, sin README) y después:
git remote set-url origin https://github.com/<cuenta-portafolio>/andesretail-data-ai-engineering.git
git push -u origin main
```

## 3. Opción B: un solo commit limpio (recomendada para el portafolio)
Sin datos personales en el historial. La historia del proyecto igual queda contada en `docs/bitacora/`.
```bash
git checkout --orphan publicar && git add -A && git commit -m "AndesRetail · Plataforma de datos E2E en Azure"
git push -u origin publicar:main
```

## 4. Después de subirlo
- **About** del repo: *"Plataforma de datos E2E en Azure: Kafka, Databricks, Airflow 3, dbt e IA. Con incidentes reales y 30 problemas documentados."*
- **Topics:** `data-engineering` `azure` `databricks` `apache-airflow` `dbt` `kafka` `lakehouse` `portfolio`.
- Fijarlo (**Pin**) en el perfil.
- Post de LinkedIn: está en `POSTS_LINKEDIN.md` de la serie. Adjuntá un GIF de `docs/gifs/`.

## 5. Autoría de los commits
En la cuenta de pruebas los commits figuran con el autor **claude**, porque los hizo el asistente. Con la **Opción B** el commit nuevo queda a tu nombre. Antes de hacerlo, configurá tu identidad:
```bash
git config user.name "Mauricio Nahuel García"
git config user.email "<el mail de tu cuenta de portafolio>"
```
El uso de IA igual queda contado con honestidad en `docs/bitacora/USO_DE_IA.md` (proyecto de ingeniería). No se esconde, se explica.
