#!/bin/bash
# Master evaluation launcher
# Run complete PQC-TLS adaptive selector evaluation with one command

set -e  # Exit on error

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}=========================================${NC}"
echo -e "${BLUE}PQC-TLS Adaptive Selector Evaluation${NC}"
echo -e "${BLUE}Master Launcher${NC}"
echo -e "${BLUE}=========================================${NC}\n"

# Activate venv
if [ -d ".venv" ]; then
    echo -e "${YELLOW}[1/3]${NC} Activating virtual environment..."
    source .venv/bin/activate
else
    echo -e "${YELLOW}Warning: .venv not found${NC}"
fi

# Run experiments
echo -e "\n${YELLOW}[2/3]${NC} Running full experimental matrix..."
echo -e "  Strategies: 4"
echo -e "  Scenarios: 5"
echo -e "  Policies: 3"
echo -e "  Floors: 3"
echo -e "  Total conditions: 180\n"

python3 scripts/run_full_evaluation.py \
    --config experiments/scenarios.json \
    --results-dir results/

if [ ! -f "results/eval_results.csv" ]; then
    echo -e "${RED}Error: eval_results.csv not created${NC}"
    exit 1
fi

echo -e "\n${GREEN}✓ Experiments complete${NC}"

# Aggregate results
echo -e "\n${YELLOW}[3/3]${NC} Aggregating results..."

python3 scripts/aggregate_eval_results.py \
    --results results/eval_results.csv \
    --output-dir results/

echo -e "\n${GREEN}✓ Aggregation complete${NC}"

# Print summary
echo -e "\n${BLUE}=========================================${NC}"
echo -e "${GREEN}✓ EVALUATION COMPLETE${NC}"
echo -e "${BLUE}=========================================${NC}\n"

echo -e "Output files:"
ls -lh results/*.csv 2>/dev/null | awk '{print "  " $9 " (" $5 ")"}'

echo -e "\nQuick summary:"
echo -e "  Raw results: ${BLUE}results/eval_results.csv${NC}"
echo -e "  Summary metrics: ${BLUE}results/eval_summary.csv${NC}"
echo -e "  Selection distribution: ${BLUE}results/selection_distribution.csv${NC}"
echo -e "  Adaptive vs static: ${BLUE}results/adaptive_vs_static.csv${NC}"
echo -e "  Failure analysis: ${BLUE}results/failure_analysis.csv${NC}"

echo -e "\nView results:"
echo -e "  ${BLUE}head results/eval_summary.csv${NC}"
echo -e "  ${BLUE}head results/adaptive_vs_static.csv${NC}"
echo -e "  ${BLUE}head results/failure_analysis.csv${NC}"

echo -e "\nDocumentation:"
echo -e "  ${BLUE}cat EVALUATION_FRAMEWORK_README.md${NC}\n"
