#!/bin/bash
# 快捷运行测试脚本

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

# 覆盖率存储
BACKEND_COVERAGE=""
FRONTEND_COVERAGE=""

# 清理测试临时文件
cleanup() {
    echo -e "${YELLOW}清理测试临时文件...${NC}"
    rm -rf "$PROJECT_ROOT/frontend/coverage"
    rm -f "$PROJECT_ROOT/frontend/vitest-*.txt"
    rm -f "$PROJECT_ROOT/backend/.coverage"
    rm -rf "$PROJECT_ROOT/backend/.pytest_cache"
    rm -rf "$PROJECT_ROOT/backend/__pycache__"
    rm -rf "$PROJECT_ROOT/backend/tests/__pycache__"
}

print_help() {
    echo -e "${BLUE}用法: $0 [选项]${NC}"
    echo ""
    echo "选项:"
    echo "  all       运行前后端所有测试 (默认)"
    echo "  backend   仅运行后端测试"
    echo "  frontend  仅运行前端测试"
    echo "  -c, --coverage  生成覆盖率报告"
    echo "  -v, --verbose   详细输出"
    echo "  -h, --help      显示帮助"
    echo ""
    echo "示例:"
    echo "  $0              # 运行所有测试"
    echo "  $0 backend      # 仅后端"
    echo "  $0 frontend -c  # 前端带覆盖率"
    echo "  $0 all -v       # 所有测试详细输出"
}

run_backend_tests() {
    echo -e "${BLUE}========== 运行后端测试 ==========${NC}"
    cd "$PROJECT_ROOT/backend"
    
    local output
    local exit_code
    
    if [ "$COVERAGE" = true ]; then
        if [ "$VERBOSE" = true ]; then
            output=$(python -m pytest tests/ -v --cov=app --cov-report=term-missing 2>&1) || true
        else
            output=$(python -m pytest tests/ --cov=app --cov-report=term-missing 2>&1) || true
        fi
        # 提取覆盖率
        BACKEND_COVERAGE=$(echo "$output" | grep "^TOTAL" | awk '{print $NF}')
    else
        if [ "$VERBOSE" = true ]; then
            output=$(python -m pytest tests/ -v 2>&1) || true
        else
            output=$(python -m pytest tests/ 2>&1) || true
        fi
    fi
    
    echo "$output"
    
    if echo "$output" | grep -q "passed"; then
        echo -e "${GREEN}后端测试通过${NC}"
        return 0
    else
        echo -e "${RED}后端测试失败${NC}"
        return 1
    fi
}

run_frontend_tests() {
    echo -e "${BLUE}========== 运行前端测试 ==========${NC}"
    cd "$PROJECT_ROOT/frontend"
    
    local output
    
    if [ "$COVERAGE" = true ]; then
        output=$(pnpm test:coverage 2>&1) || true
        # 提取覆盖率 (All files 行的最后一个百分比)
        FRONTEND_COVERAGE=$(echo "$output" | grep "All files" | awk '{for(i=1;i<=NF;i++) if($i ~ /%$/) last=$i} END{print last}')
    else
        output=$(pnpm test:run 2>&1) || true
    fi
    
    echo "$output"
    
    if echo "$output" | grep -q "passed"; then
        echo -e "${GREEN}前端测试通过${NC}"
        return 0
    else
        echo -e "${RED}前端测试失败${NC}"
        return 1
    fi
}

# 默认值
TARGET="all"
COVERAGE=true
VERBOSE=false

# 解析参数
while [[ $# -gt 0 ]]; do
    case $1 in
        all|backend|frontend)
            TARGET="$1"
            shift
            ;;
        -c|--coverage)
            COVERAGE=true
            shift
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -h|--help)
            print_help
            exit 0
            ;;
        *)
            echo -e "${RED}未知参数: $1${NC}"
            print_help
            exit 1
            ;;
    esac
done

echo -e "${YELLOW}测试目标: $TARGET${NC}"
[ "$COVERAGE" = true ] && echo -e "${YELLOW}覆盖率: 开启${NC}"
[ "$VERBOSE" = true ] && echo -e "${YELLOW}详细输出: 开启${NC}"
echo ""

BACKEND_RESULT=0
FRONTEND_RESULT=0

case $TARGET in
    all)
        run_backend_tests || BACKEND_RESULT=1
        echo ""
        run_frontend_tests || FRONTEND_RESULT=1
        ;;
    backend)
        run_backend_tests || BACKEND_RESULT=1
        ;;
    frontend)
        run_frontend_tests || FRONTEND_RESULT=1
        ;;
esac

echo ""
echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║           测 试 汇 总 报 告            ║${NC}"
echo -e "${BLUE}╠════════════════════════════════════════╣${NC}"
if [ "$TARGET" = "all" ] || [ "$TARGET" = "backend" ]; then
    if [ $BACKEND_RESULT -eq 0 ]; then
        if [ -n "$BACKEND_COVERAGE" ]; then
            echo -e "${BLUE}║${NC} 后端: ${GREEN}通过${NC}  覆盖率: ${CYAN}${BACKEND_COVERAGE}${NC}"
        else
            echo -e "${BLUE}║${NC} 后端: ${GREEN}通过${NC}"
        fi
    else
        echo -e "${BLUE}║${NC} 后端: ${RED}失败${NC}"
    fi
fi
if [ "$TARGET" = "all" ] || [ "$TARGET" = "frontend" ]; then
    if [ $FRONTEND_RESULT -eq 0 ]; then
        if [ -n "$FRONTEND_COVERAGE" ]; then
            echo -e "${BLUE}║${NC} 前端: ${GREEN}通过${NC}  覆盖率: ${CYAN}${FRONTEND_COVERAGE}${NC}"
        else
            echo -e "${BLUE}║${NC} 前端: ${GREEN}通过${NC}"
        fi
    else
        echo -e "${BLUE}║${NC} 前端: ${RED}失败${NC}"
    fi
fi
echo -e "${BLUE}╚════════════════════════════════════════╝${NC}"

# 清理临时文件
cleanup

# 返回最终状态
if [ $BACKEND_RESULT -ne 0 ] || [ $FRONTEND_RESULT -ne 0 ]; then
    exit 1
fi
exit 0
