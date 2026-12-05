#!/bin/bash
makeflow --jx ./cm1lp_bp.jx -T vine --project-name "${VINE_MANAGER_NAME}" --jx-define=cprefix="\"${CONDA_PREFIX}\""
