-- Databricks notebook source
-- Crea la estructura de Unity Catalog para un entorno (dev o prod).
-- Se corre UNA vez por entorno (el job "setup" del bundle lo hace con el parámetro catalog).
--
-- Por qué catálogos separados (andes_dev / andes_prod) y no solo esquemas:
--   Unity Catalog da permisos por catálogo. Los desarrolladores escriben en andes_dev; en
--   andes_prod solo escribe el service principal de CI/CD. Nadie "prueba en prod" por error.

-- El CATÁLOGO lo crea infra/databricks/setup_uc.sh con su ubicación en ADLS (MANAGED LOCATION).
-- Acá no: este workspace no tiene almacenamiento raíz de metastore y CREATE CATALOG sin ubicación falla (P-14).
USE CATALOG IDENTIFIER(:catalog);

CREATE SCHEMA IF NOT EXISTS bronze COMMENT 'Datos crudos tal como llegan. Append-only. Nunca se corrigen.';
CREATE SCHEMA IF NOT EXISTS silver COMMENT 'Datos limpios, tipados, deduplicados. Una fila = un hecho real.';
CREATE SCHEMA IF NOT EXISTS gold   COMMENT 'Modelos de negocio (dbt). Lo que consumen dashboards, analistas e IA.';
CREATE SCHEMA IF NOT EXISTS ops    COMMENT 'Operación: corridas, incidentes, watermarks, checkpoints.';

CREATE VOLUME IF NOT EXISTS ops.checkpoints COMMENT 'Checkpoints de Structured Streaming (offsets procesados).';

CREATE TABLE IF NOT EXISTS ops.pipeline_runs (
  run_id STRING, job STRING, status STRING, rows_written BIGINT, error STRING,
  started_at TIMESTAMP, finished_at TIMESTAMP)
COMMENT 'Una fila por corrida de cada job. La lee el agente de operaciones.';

CREATE TABLE IF NOT EXISTS ops.watermarks (source STRING, watermark TIMESTAMP, updated_at TIMESTAMP)
COMMENT 'Último updated_at procesado por cada tabla de Azure SQL (carga incremental).';

CREATE TABLE IF NOT EXISTS ops.incidents (
  incident_id STRING, opened_at TIMESTAMP, severity STRING, title STRING, symptom STRING,
  root_cause STRING, fix STRING, status STRING, runbook STRING, closed_at TIMESTAMP)
COMMENT 'Registro de incidentes (tipo Jira). Lo usan el agente de IA y los postmortems.';
