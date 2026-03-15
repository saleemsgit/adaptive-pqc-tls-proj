import pandas as pd

# Read KEM benchmark results from HTML
url_kem = 'https://bench.cr.yp.to/results-kem/amd64-freshwrap,big.html'
kem_data = pd.read_html(url_kem, header=0)[0]  # Read the first table

# Save to CSV
kem_data.to_csv('raptor_cove.csv', index=False)

# You can also perform any data cleaning or transformation needed here.
print(kem_data.head())
