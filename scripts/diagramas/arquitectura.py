"""Arquitectura de AndesRetail con íconos oficiales (librería `diagrams`). Uso: python arquitectura.py"""
from diagrams import Cluster, Diagram, Edge
from diagrams.azure.analytics import Databricks, EventHubs
from diagrams.azure.compute import VM
from diagrams.azure.database import SQLDatabases
from diagrams.azure.managementgovernance import AutomationAccounts, CostManagementAndBilling
from diagrams.azure.security import KeyVaults
from diagrams.azure.storage import DataLakeStorage
from diagrams.onprem.analytics import Dbt
from diagrams.onprem.ci import GithubActions
from diagrams.onprem.client import Users
from diagrams.onprem.vcs import Github
from diagrams.onprem.workflow import Airflow
from diagrams.programming.language import Python

graph = {"fontsize": "26", "fontname": "Helvetica", "pad": "0.6", "nodesep": "0.9", "ranksep": "1.4", "splines": "spline",
         "label": "AndesRetail · Plataforma de datos en Azure (todo con tope de 10 USD)", "labelloc": "t"}
node = {"fontsize": "15", "fontname": "Helvetica"}
edge = {"fontsize": "13", "fontname": "Helvetica"}

with Diagram("", filename="arquitectura_azure", show=False, direction="LR", graph_attr=graph,
             node_attr=node, edge_attr=edge, outformat=["png", "svg"]):
    with Cluster("Fuentes simuladas\n(generador Python)"):
        gen = Python("andes_gen")
    with Cluster("Azure · rg-andesretail-lab", graph_attr={"bgcolor": "#eef6ff", "fontsize": "18"}):
        eh = EventHubs("Event Hubs\n(Kafka) pos-sales")
        sql = SQLDatabases("Azure SQL\ne-commerce (serverless)")
        adls = DataLakeStorage("ADLS Gen2\nlanding · lakehouse")
        kv = KeyVaults("Key Vault\nsecretos")
        with Cluster("Orquestación", graph_attr={"bgcolor": "#e6fcf5"}):
            vm = VM("VM D2as_v7")
            af = Airflow("Airflow 3\n3 DAGs")
        with Cluster("Databricks · Unity Catalog", graph_attr={"bgcolor": "#fff4e6"}):
            dbx = Databricks("Jobs serverless\nbronze → silver")
            dbt = Dbt("dbt\ngold + 28 tests")
            agent = Databricks("Agente IA\n(Llama 3.3 70B)")
        with Cluster("Guardián de costos", graph_attr={"bgcolor": "#fff5f5"}):
            budget = CostManagementAndBilling("Budget 10 USD\n50/80/100 %")
            auto = AutomationAccounts("Runbook\nborra el RG")
    with Cluster("CI/CD"):
        gh = Github("GitHub")
        ga = GithubActions("Actions\ntests + deploy")
    users = Users("Comercial /\nDirección")

    gen >> Edge(label="ventas en vivo") >> eh
    gen >> Edge(label="pedidos") >> sql
    gen >> Edge(label="CSV / JSON") >> adls
    vm - af
    af >> Edge(label="run_now (deferrable)", color="#0c8599", style="bold") >> dbx
    af >> Edge(label="dbt build", color="#0c8599", style="bold") >> dbt
    eh >> Edge(label="streaming") >> dbx
    sql >> Edge(label="JDBC incremental") >> dbx
    adls >> Edge(label="Auto Loader") >> dbx
    kv >> Edge(label="secret scope", style="dashed", color="#e67700") >> dbx
    dbx >> Edge(label="silver") >> dbt
    dbt >> Edge(label="dashboard + Genie") >> users
    dbx >> Edge(label="ops.job_runs", style="dashed") >> agent
    budget >> Edge(label="alerta 100 %", color="#e03131") >> auto
    gh >> ga >> Edge(label="bundle deploy", style="dashed") >> dbx
