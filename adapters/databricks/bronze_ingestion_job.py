# Databricks notebook source
# MAGIC %pip install openpyxl
# MAGIC
# MAGIC dbutils.library.restartPython()

# COMMAND ----------

df_ghg = spark.read.csv("/Volumes/workspace/default/raw_data/2005-24-local-authority-ghg-emissions-csv-dataset (1).csv", header=True, inferSchema=True)
df_ghg.write.format("delta") \
    .mode("overwrite") \
    .option("delta.columnMapping.mode", "name") \
    .saveAsTable("workspace.default.bronze_ghg")

# COMMAND ----------

df_waste = spark.read.csv("/Volumes/workspace/default/raw_data/Waste+Collection+data+England+2024-25.csv", header=True, inferSchema=True)
df_waste.write.format("delta") \
    .mode("overwrite") \
    .option("delta.columnMapping.mode", "name") \
    .saveAsTable("workspace.default.bronze_waste")

# COMMAND ----------

import pandas as pd

renew_path = "/Volumes/workspace/default/raw_data/Renewable_electricity_by_local_authority_2014_2025.xlsx"
sheets = [s for s in pd.ExcelFile(renew_path).sheet_names if s.startswith("LA - Capacity") or s.startswith("LA - Generation")]

frames = []
for sheet in sheets:
    df = pd.read_excel(renew_path, sheet_name=sheet, header=None)
    df["source_sheet"] = sheet
    frames.append(df)

df_renew_raw = pd.concat(frames, ignore_index=True).astype(str)
spark.createDataFrame(df_renew_raw).write.format("delta").mode("overwrite").saveAsTable("workspace.default.bronze_renewable")

# COMMAND ----------

print("GHG:", spark.table("workspace.default.bronze_ghg").count())
print("Waste:", spark.table("workspace.default.bronze_waste").count())
print("Renewable:", spark.table("workspace.default.bronze_renewable").count())

# COMMAND ----------

