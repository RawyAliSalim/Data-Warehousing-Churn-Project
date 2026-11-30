# Phase 2 fix guide (Group 7)

Order: **Step 0 → 1 → 2 → 3 → 4 → 5 → 6**. Every expression below has been checked against the real column names in the `.dtsx` files and the CSVs.

General SSIS rule for every edit: after you change a table in SSMS, open the **OLE DB Destination**, click **Mappings**, and click **OK** so SSIS refreshes the table's metadata. Then make sure each new column has an arrow from the input. Columns you deleted show as warnings until you do this.

---

## Step 0. Prepare the database (SSMS)

1. Open [SQL/06_phase2_validation.sql](../SQL/06_phase2_validation.sql) in SSMS.
2. Run **SECTION 1 only**. It changes the 4 tables and empties the 5 individual dims.
3. **Do not run** `SQL/00_complete_churn_etl_setup.sql`. It makes `Fact_Churn.Risk_Profile_Key NOT NULL`, but `Load_Fact.dtsx` never fills that column, so the fact load would fail. Keep using `02_create_star_schema.sql`.

---

## Step 1. Mahmoud: Dim_Late_Payer.dtsx (the only real error)

**The filter is already correct in the package:** `(DT_I4)[Payment Delay] >= 20`, wired from output `Valid`. The report still shows the old expression, so the main job here is new evidence plus one bug fix.

1. **Derived Column 1**: the `Segment_Code` expression is `REPLACE(Segment," "," ")`. It replaces a space with a space, so it does nothing (this is the "expression error" the instructor saw). Change it to:
   ```
   REPLACE(Segment," ","_")
   ```
2. In the same Derived Column, add a new column, **Add as new column**:
   - Name: `Delay_Severity`
   - Expression: `(DT_I4)[Payment Delay] >= 25 ? (DT_WSTR,10)"Severe" : (DT_WSTR,10)"High"`
   - Every row is already ≥ 20, so two levels are enough.
3. Optional: rename the Conditional Split output from `Valid` to `LatePayers` so it is obvious.
4. Destination → Mappings → OK → map `Delay_Severity`.
5. Right-click the path between the Conditional Split and the Derived Column → **Enable Data Viewer**. Run the package.
6. **Expected:** 64,374 rows read, **29,959** rows to the destination. (The source is the *testing* file only. The 131,164 in the action plan is for both files, so it does not apply here.)
7. Run queries **2.1** in SSMS. `Min_Delay` must be **20**; Severe = 16,628, High = 13,331.
8. **Report:** replace the old Conditional Split screenshot. Add the green data flow with row counts, the data viewer, the Derived Column editor, and the 3 query results.

---

## Step 2. Rawy: Dim_Billing.dtsx

1. Open the **Derived Column**. **Delete** the two rows `Charge_Dollars` (`TOKEN(MonthlyCharges,".",1)`) and `Charge_Cents`.
2. Add two new columns:

   | Name | Expression |
   |---|---|
   | `Monthly_Charges_Num` | `(DT_NUMERIC,10,2)MonthlyCharges` |
   | `Charge_Band` | `(DT_R8)MonthlyCharges < 35 ? (DT_WSTR,10)"Low" : ((DT_R8)MonthlyCharges < 70 ? (DT_WSTR,10)"Medium" : (DT_WSTR,10)"High")` |

   Keep `Contract_Code` and `Payment_Code` as they are.
3. Destination → Mappings → OK → map `Monthly_Charges_Num` and `Charge_Band`.
4. Run. **Expected: 7,043 rows.**
5. Query **2.2**: High 3,591 / Low 1,731 / Medium 1,721. Min charge in Low < 35, etc.
6. **Report:** explain *why*: "Splitting the charge into dollars and cents had no analytical use. The charge is now stored as a number so it can be summed and averaged, and `Charge_Band` lets analysts compare churn across price levels."
7. Filter justification: Dim_Billing has **no filter**, so say that. If Dim_Internet_Service keeps the filter `InternetService != "No"`, write: "This dimension describes internet subscribers. The 1,526 customers without internet have no internet attributes to analyse, so they are excluded; they remain in the fact table."

---

## Step 3. Mohamed: Dim_Spend_Profile.dtsx and Dim_Streaming.dtsx

### Dim_Spend_Profile
1. Derived Column: **delete** `Spend_Whole` and `Spend_Decimal`.
2. Add:

   | Name | Expression |
   |---|---|
   | `Spend_Band` | `(DT_R8)[Total Spend] < 300 ? (DT_WSTR,10)"Low" : ((DT_R8)[Total Spend] <= 700 ? (DT_WSTR,10)"Medium" : (DT_WSTR,10)"High")` |
   | `Spend_Per_Month` | `(DT_I4)[Tenure] == 0 ? (DT_NUMERIC,10,2)0 : (DT_NUMERIC,10,2)((DT_R8)[Total Spend] / (DT_I4)[Tenure])` |

3. Mappings → map both. Run. **Expected: 249,999 rows** (churned customers in the *training* file; the action plan's 280,492 is for both files).
4. Query **2.3**: Medium 111,849 / High 80,385 / Low 57,765.
5. **Justification for the churn filter:** "This dimension profiles the spending of customers who churned, to estimate lost revenue. 249,999 of 440,832 training records are churned; active customers are still in Fact_Churn."

### Dim_Streaming
1. **Derived Column** (the first one): change `Streaming_Package` to:
   ```
   StreamingTV == "Yes" && StreamingMovies == "Yes" ? (DT_WSTR,20)"full streaming" : (StreamingTV == "Yes" ? (DT_WSTR,20)"tv only" : (DT_WSTR,20)"movies only")
   ```
2. **Derived Column 1**: `Package_Name` currently gives `Tv only` (only the first letter is upper-cased). Replace with a fixed mapping so names are consistent:
   ```
   Streaming_Package == "full streaming" ? (DT_WSTR,20)"Full Streaming" : (Streaming_Package == "tv only" ? (DT_WSTR,20)"TV Only" : (DT_WSTR,20)"Movies Only")
   ```
   Change `Package_Code` to `REPLACE(Package_Name," ","_")` so it gives `Full_Streaming`, `TV_Only`, `Movies_Only`.
3. Run. **Expected: 3,499 rows** (Full_Streaming 1,940 / Movies_Only 792 / TV_Only 767). Query **2.4**.
4. **Justification:** "Only customers who stream something are kept. 3,544 customers have no streaming (2,018 chose none, 1,526 have no internet), so there is no package to describe."

---

## Step 4. Khaled: Dim_Subscription_Plan.dtsx (Option A, recommended)

1. **Conditional Split**: change the `Valid` condition from
   `CustomerID != "" && [Contract Length] != "Monthly"` to:
   ```
   CustomerID != ""
   ```
   This keeps the blank-row filter (the training file has 1 empty row) and keeps Monthly customers.
2. **Derived Column**: add `Is_Long_Term_Contract` with expression:
   ```
   [Contract Length] != "Monthly"
   ```
   (This already returns DT_BOOL, which loads into the BIT column.)
3. Mappings → map `Is_Long_Term_Contract`. Run. **Expected: 505,206 rows.**
4. Query **2.5**. It shows the Monthly churn rate (about 90%) vs Annual/Quarterly (about 46%). Put this in the report: it proves *why* Monthly must stay in a churn warehouse.
5. **Report:** "Monthly contracts (109,234 records) are the highest-risk group, so they are no longer excluded. A flag column lets analysts filter long-term customers with `WHERE Is_Long_Term_Contract = 1`. Only the one blank record is removed."
6. Dim_Customer_Activity filters `Support Calls >= 5`. Add a justification: "This dimension studies customers with frequent support contact, a known churn signal."

---

## Step 5. Everyone: fact table check (Load_Fact)

The action plan suggests "-1 Unknown" rows in every filtered dimension. **You don't need that here.** `Fact_Churn` has foreign keys only to Dim_Customer, Dim_Contract, Dim_Payment and Dim_Subscription, and none of those are filtered. The 8 individual dims are standalone analysis dims; no fact row points at them, so filtering them cannot lose fact rows.

What you *do* need is proof:
1. Run `Master.dtsx`, then the 8 individual packages.
2. Run queries **2.6** and **2.7**. Staging_Rows must equal Fact_Rows, and every Missing_* must be 0.
3. One caveat: `Lookup Customer` is set to "Redirect rows to no match output", but that output isn't connected, so unmatched rows would vanish silently. If 2.6 shows equal counts, you're fine; just mention it in the report. If not, open Lookup Customer and set it to **Fail component** so the error shows.
4. **Report:** add a short paragraph: "The filtered dimensions are not referenced by Fact_Churn, so no fact rows are lost. Staging and fact row counts match (X = X), and every foreign key resolves."

---

## Step 6. Report and discussion

- Replace every old screenshot that shows the removed columns (Charge_Dollars, Spend_Whole, the old Late_Payer split, and the Monthly filter).
- For each ETL show: rows before the filter → rows after (data viewer or green arrow counts) → SQL result.
- One "Filter justification" sentence per filtered dim (text above).
- Each person must be able to explain their own expressions out loud.
- Commit the updated `.dtsx` files and `06_phase2_validation.sql` to git.

### Checklist
- [ ] Step 0: Section 1 SQL run
- [ ] Mahmoud: Segment_Code fixed, Delay_Severity added, 29,959 rows, screenshots
- [ ] Rawy: split removed, Monthly_Charges_Num + Charge_Band, 7,043 rows, screenshots
- [ ] Mohamed: Spend_Band + Spend_Per_Month, consistent package names, justifications
- [ ] Khaled: Monthly kept, Is_Long_Term_Contract flag, 505,206 rows
- [ ] All: fact count = staging count, 0 orphan keys, report updated
