"""???????

?????
- ui/ui.py ?? calculate_prediction() ??? featureGen()?
  ?????????????????????
"""

import numpy as np


def featureGen(num):
    """?????????????

    ?????
    - ??????????????????????
    """
    num = num.copy()

    density = num[:, 16]
    longDiameter = num[:, 17]
    shortDiameter = num[:, 18]

    area = longDiameter * shortDiameter
    num = np.column_stack((num, area))

    age = num[:, 1]
    ageSizeInteraction = longDiameter * (age / 100.0)
    num = np.column_stack((num, ageSizeInteraction))

    age_bins = [-np.inf, 40, 60, np.inf]
    ageCategory = np.digitize(age, age_bins)
    ageCategory = np.clip(ageCategory, 1, 3)
    num = np.column_stack((num, ageCategory))

    size_bins = [-np.inf, 5, 10, 20, np.inf]
    sizeCategory = np.digitize(longDiameter, size_bins)
    sizeCategory = np.clip(sizeCategory, 1, 4)
    num = np.column_stack((num, sizeCategory))

    risk_matrix = np.array([
        [3, 4, 5],
        [2, 3, 4],
        [1, 2, 3]
    ])

    size_cat_limited = np.minimum(sizeCategory, 3).astype(int)
    age_idx = ageCategory.astype(int) - 1
    size_idx = size_cat_limited - 1

    riskCategory = risk_matrix[age_idx, size_idx]
    num = np.column_stack((num, riskCategory))

    density = np.round(density)
    density[np.isnan(density) | (density < 1)] = 1
    density[density > 3] = 3

    highRiskFlag = ((density == 3) & (longDiameter > 8)).astype(int)
    num = np.column_stack((num, highRiskFlag))

    risk_matrix2 = np.array([
        [1, 2, 3],
        [2, 3, 4],
        [3, 4, 5]
    ])

    density_idx = density.astype(int) - 1
    highRiskCategory = risk_matrix2[density_idx, size_idx]
    num = np.column_stack((num, highRiskCategory))

    highRiskFeature = (
        -num[:, 9] + num[:, 10] - num[:, 11] +
        num[:, 12] + num[:, 13] + num[:, 14] -
        num[:, 15] + num[:, 16]
    )

    num = np.column_stack((num, highRiskFeature))

    return num
