/*
    Phase 2 - schema changes + validation queries (run in SSMS on Churn_DWH)
    Run section 1 BEFORE editing the SSIS packages, section 2 AFTER running them.
    The individual dimension tables were created by the SSIS OLE DB Destination
    ("New..." button), so their column names keep the CSV headers, including
    spaces and the trailing space in [Churn ].
*/
USE Churn_DWH;
GO

/* =====================================================================
   SECTION 1 - SCHEMA CHANGES (run once, before re-running the packages)
   ===================================================================== */

-- Rawy - Dim_Billing: drop the dollar/cent split, add numeric charge + band
ALTER TABLE dbo.Dim_Billing DROP COLUMN Charge_Dollars, Charge_Cents;
ALTER TABLE dbo.Dim_Billing ADD Monthly_Charges_Num DECIMAL(10,2) NULL,
                                Charge_Band        NVARCHAR(10)  NULL;

-- Mahmoud - Dim_Late_Payer: add the delay severity column
ALTER TABLE dbo.Dim_Late_Payer ADD Delay_Severity NVARCHAR(10) NULL;

-- Mohamed - Dim_Spend_Profile: drop the whole/decimal split, add band + per-month
ALTER TABLE dbo.Dim_Spend_Profile DROP COLUMN Spend_Whole, Spend_Decimal;
ALTER TABLE dbo.Dim_Spend_Profile ADD Spend_Band      NVARCHAR(10)  NULL,
                                      Spend_Per_Month DECIMAL(10,2) NULL;

-- Khaled - Dim_Subscription_Plan: add the long-term contract flag
ALTER TABLE dbo.Dim_Subscription_Plan ADD Is_Long_Term_Contract BIT NULL;
GO

-- Empty the four tables so the re-run does not append to old rows
TRUNCATE TABLE dbo.Dim_Billing;
TRUNCATE TABLE dbo.Dim_Late_Payer;
TRUNCATE TABLE dbo.Dim_Spend_Profile;
TRUNCATE TABLE dbo.Dim_Streaming;
TRUNCATE TABLE dbo.Dim_Subscription_Plan;
GO


/* =====================================================================
   SECTION 2 - VALIDATION (run after the packages; screenshot each result)
   ===================================================================== */

-- 2.1 Mahmoud - Dim_Late_Payer   expected: 29,959 rows, MinDelay = 20
SELECT COUNT(*) AS Rows_Loaded,
       MIN(TRY_CAST([Payment Delay] AS INT)) AS Min_Delay,
       MAX(TRY_CAST([Payment Delay] AS INT)) AS Max_Delay
FROM dbo.Dim_Late_Payer;

SELECT Delay_Severity, COUNT(*) AS Customers          -- Severe 16,628 / High 13,331
FROM dbo.Dim_Late_Payer GROUP BY Delay_Severity;

SELECT TOP 10 Segment, Segment_Name, Segment_Code      -- Segment_Code must contain "_"
FROM dbo.Dim_Late_Payer;

-- 2.2 Rawy - Dim_Billing   expected: 7,043 rows (High 3,591 / Low 1,731 / Medium 1,721)
SELECT Charge_Band, COUNT(*) AS Customers,
       MIN(Monthly_Charges_Num) AS Min_Charge,
       MAX(Monthly_Charges_Num) AS Max_Charge,
       AVG(Monthly_Charges_Num) AS Avg_Charge
FROM dbo.Dim_Billing GROUP BY Charge_Band;

-- 2.3 Mohamed - Dim_Spend_Profile   expected: 249,999 rows
--     (Medium 111,849 / High 80,385 / Low 57,765)
SELECT Spend_Band, COUNT(*) AS Customers,
       AVG(Spend_Per_Month) AS Avg_Spend_Per_Month
FROM dbo.Dim_Spend_Profile GROUP BY Spend_Band;

-- 2.4 Mohamed - Dim_Streaming   expected: 3,499 rows
--     (Full_Streaming 1,940 / Movies_Only 792 / TV_Only 767)
SELECT Streaming_Package, Package_Name, Package_Code, COUNT(*) AS Customers
FROM dbo.Dim_Streaming
GROUP BY Streaming_Package, Package_Name, Package_Code;

-- 2.5 Khaled - Dim_Subscription_Plan   expected: 505,206 rows
--     (Annual 198,608 / Quarterly 197,364 / Monthly 109,234)
SELECT [Contract Length], Is_Long_Term_Contract, COUNT(*) AS Customers,
       AVG(CAST(TRY_CAST(TRY_CAST([Churn ] AS FLOAT) AS INT) AS FLOAT)) AS Churn_Rate
FROM dbo.Dim_Subscription_Plan
GROUP BY [Contract Length], Is_Long_Term_Contract;

-- 2.6 Everyone - fact table did not lose rows: the two numbers must be equal
SELECT (SELECT COUNT(*) FROM Churn_Staging.dbo.stg_Customer_All) AS Staging_Rows,
       (SELECT COUNT(*) FROM dbo.Fact_Churn)                      AS Fact_Rows;

-- 2.7 Everyone - no orphan foreign keys in the fact table (all must be 0)
SELECT
  SUM(CASE WHEN c.Customer_Key     IS NULL THEN 1 ELSE 0 END) AS Missing_Customer,
  SUM(CASE WHEN k.Contract_Key     IS NULL THEN 1 ELSE 0 END) AS Missing_Contract,
  SUM(CASE WHEN p.Payment_Key      IS NULL THEN 1 ELSE 0 END) AS Missing_Payment,
  SUM(CASE WHEN s.Subscription_Key IS NULL THEN 1 ELSE 0 END) AS Missing_Subscription
FROM dbo.Fact_Churn f
LEFT JOIN dbo.Dim_Customer     c ON f.Customer_Key     = c.Customer_Key
LEFT JOIN dbo.Dim_Contract     k ON f.Contract_Key     = k.Contract_Key
LEFT JOIN dbo.Dim_Payment      p ON f.Payment_Key      = p.Payment_Key
LEFT JOIN dbo.Dim_Subscription s ON f.Subscription_Key = s.Subscription_Key;
