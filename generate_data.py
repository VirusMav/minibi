import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(42)
Path('data').mkdir(exist_ok=True)

products = pd.DataFrame({
    'product_id': range(1, 9),
    'product': ['Laptop', 'Phone', 'Headphones', 'Tablet',
                'Monitor', 'Keyboard', 'Mouse', 'Webcam'],
    'category': ['Computers', 'Mobiles', 'Accessories', 'Mobiles',
                 'Computers', 'Accessories', 'Accessories', 'Accessories'],
    'unit_cost': [45000, 20000, 1500, 18000, 9000, 700, 300, 1200],
})

n = 1500
sales = pd.DataFrame({
    'order_id': range(1001, 1001 + n),
    'date': rng.choice(pd.date_range('2026-01-01', '2026-06-30'), n),
    'product_id': rng.integers(1, 9, n),
    'region': rng.choice(['North', 'South', 'East', 'West'], n),
    'quantity': rng.integers(1, 6, n),
})
price = products.set_index('product_id')['unit_cost'] * 1.25
sales['unit_price'] = sales['product_id'].map(price).round(0)
sales['date'] = pd.to_datetime(sales['date']).dt.date
sales = sales.sort_values('date')

sales.to_csv('data/sales.csv', index=False)
products.to_csv('data/products.csv', index=False)
print('Created data/sales.csv and data/products.csv')