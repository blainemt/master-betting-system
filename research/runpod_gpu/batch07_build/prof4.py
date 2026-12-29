import time, torch
from scipy.stats import t as tdist
nu=3.0
x = torch.randn(3000, 55)
t=time.time()
for _ in range(5):
    d = torch.distributions.StudentT(nu)
    y = d.cdf(x)
print('torch studentt cdf', (time.time()-t)/5)
print('has icdf', hasattr(d, 'icdf'))
