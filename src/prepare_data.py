import pandas as pd

df = pd.read_csv("data/egypt_cars_dataset.csv")


df.loc[df.model == "Song Plus DM-i", "fuel_type"] = "Plug-in Hybrid"
# the Song Plus DM-i is the only plug-in hybrid in the dataset. 
# All the other hybrids are regular ones, and those are fine under the label Hybrid

df["mileage_km"] = df["mileage_km"].fillna(0)


for col in df.select_dtypes(include=["object", "string"]).columns:
    df[col] = df[col].str.strip()
    # removes accidental spaces. Without it, "Sedan " and "Sedan" would count as two different body types.


# EVs use kWh/100km, so we flag them to avoid comparing them with petrol L/100km
df["is_ev"] = df.fuel_type == "Electric" 

print("Shape:", df.shape)
print("\nMissing values:\n", df.isna().sum()[df.isna().sum() > 0])
print("\nNew vs used:\n", df.condition.value_counts())
print("\nFuel types:\n", df.fuel_type.value_counts())
print("\nPrice range:", df.price_egp.min(), "-", df.price_egp.max())
print("\nDuplicate car_ids:", df.car_id.duplicated().sum())

# Save the clean version
df.to_csv("data/cars_clean.csv", index=False)
print("\nSaved data/cars_clean.csv")