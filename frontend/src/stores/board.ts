import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import {
  type BoardWithCreator,
  type BoardList,
  getBoards,
  getBoard,
  getBoardLists,
  createBoard,
  updateBoard,
  deleteBoard,
  createBoardList,
  updateBoardList,
  deleteBoardList,
  reorderBoardLists,
  type CreateBoardParams,
  type UpdateBoardParams,
  type CreateListParams,
  type UpdateListParams,
  type ReorderListsParams
} from '@/api/board'

export const useBoardStore = defineStore('board', () => {
  // 看板列表
  const boards = ref<BoardWithCreator[]>([])

  // 当前选中的看板
  const currentBoard = ref<BoardWithCreator | null>(null)

  // 最后访问的看板路由
  const lastBoardRoute = ref<string | null>(localStorage.getItem('lastBoardRoute'))

  // 当前看板的列表
  const currentLists = ref<BoardList[]>([])

  // 分离的加载状态
  const boardsLoading = ref(false)
  const boardDetailLoading = ref(false)
  const listsLoading = ref(false)

  // 兼容旧的 loading 属性
  const loading = computed(() => boardsLoading.value || boardDetailLoading.value || listsLoading.value)

  // 获取看板列表
  async function fetchBoards(teamId?: number) {
    boardsLoading.value = true
    try {
      const res = await getBoards(teamId)
      boards.value = res.data.data
    } finally {
      boardsLoading.value = false
    }
  }

  // 获取看板详情
  async function fetchBoardDetail(boardId: number) {
    boardDetailLoading.value = true
    try {
      const res = await getBoard(boardId)
      currentBoard.value = res.data.data
      return res.data.data
    } finally {
      boardDetailLoading.value = false
    }
  }

  // 获取看板的列表
  async function fetchLists(boardId: number) {
    listsLoading.value = true
    try {
      const res = await getBoardLists(boardId)
      currentLists.value = res.data.data
      return res.data.data
    } finally {
      listsLoading.value = false
    }
  }

  // 创建看板
  async function addBoard(params: CreateBoardParams): Promise<BoardWithCreator> {
    const res = await createBoard(params)
    const newBoard = res.data.data
    boards.value.unshift(newBoard)
    return newBoard
  }

  // 更新看板
  async function editBoard(boardId: number, params: UpdateBoardParams) {
    const res = await updateBoard(boardId, params)
    const updatedData = res.data.data
    // 更新本地状态
    if (currentBoard.value?.id === boardId) {
      currentBoard.value = {
        ...currentBoard.value,
        name: updatedData.name,
        description: updatedData.description,
        updated_at: updatedData.updated_at,
      }
    }
    // 更新列表中的看板
    const boardInList = boards.value.find(b => b.id === boardId)
    if (boardInList) {
      boardInList.name = updatedData.name
      boardInList.description = updatedData.description
      boardInList.updated_at = updatedData.updated_at
    }
    return updatedData
  }

  // 删除看板
  async function removeBoard(boardId: number) {
    await deleteBoard(boardId)
    // 清除当前看板
    if (currentBoard.value?.id === boardId) {
      currentBoard.value = null
      currentLists.value = []
    }
    // 从列表中移除
    boards.value = boards.value.filter(b => b.id !== boardId)
  }

  // 创建列表
  async function addList(boardId: number, params: CreateListParams) {
    const res = await createBoardList(boardId, params)
    currentLists.value.push(res.data.data)
    return res.data.data
  }

  // 更新列表
  async function editList(boardId: number, listId: number, params: UpdateListParams) {
    const res = await updateBoardList(boardId, listId, params)
    const updatedData = res.data.data
    // 更新本地列表
    const listInArr = currentLists.value.find(l => l.id === listId)
    if (listInArr && updatedData.name) {
      listInArr.name = updatedData.name
    }
    return updatedData
  }

  // 删除列表
  async function removeList(boardId: number, listId: number) {
    await deleteBoardList(boardId, listId)
    currentLists.value = currentLists.value.filter(l => l.id !== listId)
  }

  // 批量排序列表
  async function reorderLists(boardId: number, params: ReorderListsParams) {
    const res = await reorderBoardLists(boardId, params)
    currentLists.value = res.data.data
    return res.data.data
  }

  // 本地更新列表顺序（拖拽即时反馈）
  function updateListLocal(lists: BoardList[]) {
    currentLists.value = lists.map((item, index) => ({
      ...item,
      position: item.position ?? index
    }))
  }

  // 清除当前看板状态
  function clearCurrentBoard() {
    currentBoard.value = null
    currentLists.value = []
  }

  // 设置最后访问的看板路由
  function setLastBoardRoute(route: string | null) {
    lastBoardRoute.value = route
    if (route) {
      localStorage.setItem('lastBoardRoute', route)
    } else {
      localStorage.removeItem('lastBoardRoute')
    }
  }

  return {
    boards,
    currentBoard,
    currentLists,
    lastBoardRoute,
    loading,
    boardsLoading,
    boardDetailLoading,
    listsLoading,
    fetchBoards,
    fetchBoardDetail,
    fetchLists,
    addBoard,
    editBoard,
    removeBoard,
    addList,
    editList,
    removeList,
    reorderLists,
    updateListLocal,
    clearCurrentBoard,
    setLastBoardRoute
  }
})
