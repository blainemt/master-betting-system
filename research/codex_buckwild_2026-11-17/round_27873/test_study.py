from datetime import date, timedelta
import math
import study


def test_joint_formula_matches_enumeration():
    x,z=1.5,1.2
    base,joint=study.probabilities(x,z)
    brute=sum(math.exp(-x)*x**i/math.factorial(i)*math.exp(-z)*z**j/math.factorial(j) for i in range(2,20) for j in range(20) if i+j>=3)
    assert abs(joint-brute)<1e-12
    assert joint>base


def test_same_day_isolation_and_history_minimum():
    rows=[]; d=date(2022,1,1)
    for i in range(5): rows.append((d+timedelta(days=i),'2021-22','A','B',1,0))
    rows.extend([(d+timedelta(days=5),'2023-24','A','B',8,0),(d+timedelta(days=5),'2023-24','A','B',0,8)])
    result,excluded=study.forecasts(rows)
    assert excluded==0 and len(result)==2
    assert result[0][3:]==result[1][3:]
    assert abs(result[0][4]-study.probabilities(1,0)[1])<1e-12
    assert study.forecasts(rows[:4]+[rows[5]])[1]==1


def test_loss_and_holm():
    rows=[('2024-01-01','2023-24',i%2,.25,.4) for i in range(10)]
    result=study.calculate(rows)
    assert result['n']==10 and all(0<=m['holm_p']<=1 for m in result['metrics'])
    assert all(math.isfinite(m['candidate']) for m in result['metrics'])
