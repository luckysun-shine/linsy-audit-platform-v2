<template>
  <div class="iframe-page-container">
    <!-- 加载状态 -->
    <div v-if="loading" class="loading-overlay">
      <el-icon class="loading-icon"><Loading /></el-icon>
      <div class="loading-text">正在加载...</div>
    </div>

    <!-- 错误提示 -->
    <div v-if="hasError" class="error-overlay">
      <el-icon class="error-icon"><WarningFilled /></el-icon>
      <div class="error-title">无法加载内容</div>
      <div class="error-message">{{ errorMessage }}</div>
      <div class="error-actions">
        <el-button type="primary" @click="handleRetry">重试</el-button>
        <el-button @click="handleOpenInNewTab">在新标签页中打开</el-button>
      </div>
      <div class="error-tips">
        <div class="tip-title">检测到的问题：</div>
        <ul>
          <li><strong>"App with code ... not found"</strong>：应用代码（app_code）不正确</li>
          <li><strong>400 BAD REQUEST</strong>：API 请求失败，可能是 app_code 或认证信息错误</li>
          <li><strong>x-frame-options: DENY</strong>：服务器可能禁止了 iframe 嵌入</li>
        </ul>
        <div class="tip-title" style="margin-top: 16px;">解决方案：</div>
        <ul>
          <li><strong>查找正确的 app_code</strong>：
            <ol style="margin-left: 20px; margin-top: 8px;">
              <li>登录 dify 管理界面</li>
              <li>进入应用设置 → "发布" 或 "分享" 页面</li>
              <li>查看"公开访问 URL"或"分享链接"</li>
              <li>从 URL 中提取正确的 app_code（通常与 app_id 不同）</li>
            </ol>
          </li>
          <li><strong>配置 iframe 嵌入</strong>：在 dify 应用设置中启用"允许 iframe 嵌入"选项</li>
          <li><strong>左侧会话历史</strong>：须使用 <code>/chat/{token}</code>（Web 应用），不要用 <code>/chatbot/{token}</code> 精简嵌入地址</li>
          <li><strong>使用新窗口打开</strong>：点击下方按钮在新标签页中打开（不受 iframe 限制）</li>
          <li><strong>检查应用状态</strong>：确认应用已发布且允许公开访问</li>
        </ul>
        <div class="tip-title" style="margin-top: 16px;">尝试的 URL 格式：</div>
        <ul style="font-size: 12px; color: #909399;">
          <li v-for="(url, index) in difyUrlOptions" :key="index">
            {{ index + 1 }}. {{ url }}
          </li>
        </ul>
      </div>
    </div>

    <!-- iframe 容器 -->
    <div class="iframe-wrapper" :class="{ 'has-error': hasError }">
      <iframe
        ref="iframeRef"
        :src="iframeUrl"
        class="dify-iframe"
        frameborder="0"
        allow="microphone"
        sandbox="allow-same-origin allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-storage-access-by-user-activation"
        @load="handleLoad"
        @error="handleError"
      ></iframe>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Loading, WarningFilled } from '@element-plus/icons-vue'

const route = useRoute()
const iframeRef = ref(null)
const loading = ref(true)
const hasError = ref(false)
const errorMessage = ref('')

// Dify 配置
// 正确的嵌入访问地址：http://fnos4.luckysun.vip:33080/chat/UMtTTklxhb3NPkv7
const difyBaseUrl = 'http://fnos4.luckysun.vip:33080'
const difyChatCode = 'UMtTTklxhb3NPkv7'
const difyApiKey = ''

// 构建 dify 聊天机器人 URL
// 正确的格式：/chat/{chat_code}
const buildDifyUrl = (includeApiKey = false) => {
  // 使用正确的 /chat/{code} 格式
  const baseUrl = `${difyBaseUrl}/chat/${difyChatCode}`
  
  // 如果需要添加 API 密钥（通常 iframe 嵌入不需要）
  if (includeApiKey) {
    const separator = baseUrl.includes('?') ? '&' : '?'
    return `${baseUrl}${separator}api_key=${difyApiKey}`
  }
  
  return baseUrl
}

// 默认 URL（使用正确的 /chat/{code} 格式）
const defaultDifyUrl = buildDifyUrl(false)

// Dify 自建服务地址
const difySelfHost = 'http://10.20.2.73'

/**
 * Web 应用地址（/chat/{token}）：含左侧会话历史、新对话列表。
 * 发布页「嵌入网站」给的 /chatbot/{token} 为精简嵌入，默认无左侧历史栏。
 */
const difyWebAppUrl = (token) => `${difySelfHost}/chat/${token}`

/** 将发布页给的 /chatbot/ 链接转为带会话历史的 /chat/ 链接 */
const normalizeDifyEmbedUrl = (url) => {
  if (!url || typeof url !== 'string') return url
  return url.replace(/\/chatbot\//i, '/chat/')
}

// 各工具 token（与 Dify 发布 → 嵌入/访问 中的 token 一致，路径用 /chat/ 而非 /chatbot/）
const intelligentQaChatbotUrl = difyWebAppUrl('515RlPZGmH0HNO5o')
const generateAnalysisIdeasChatbotUrl = difyWebAppUrl('2FQV1wzTeW4FFe8l')
const supervisionReportAiChatbotUrl = difyWebAppUrl('UoHu0msbUIrkFEWd')

// 审监推文助手（路由仍为 small-data-diagnosis）
const integrityPostAssistantChatbotUrl = difyWebAppUrl('ZRwWRsKXB3k8xTBI')

// 备选 URL 选项（如果需要）
const difyUrlOptions = [
  buildDifyUrl(false),  // 不带 API 密钥（推荐）
  buildDifyUrl(true),   // 带 API 密钥（如果需要）
]

// 导出给模板使用
const exposedDifyUrlOptions = difyUrlOptions

// 不同模块的URL配置（可以根据需要扩展）
const moduleUrls = {
  'intelligent-qa': intelligentQaChatbotUrl,
  'ai-data-analysis': defaultDifyUrl,
  'generate-analysis-ideas': generateAnalysisIdeasChatbotUrl,
  'generate-code': supervisionReportAiChatbotUrl,
  'small-data-diagnosis': integrityPostAssistantChatbotUrl,
  'customer-investigation': defaultDifyUrl,
  'employee-pre-investigation': defaultDifyUrl,
  'nepotism-query': defaultDifyUrl,
  'supplier-risk': defaultDifyUrl,
  'fraud-clue': defaultDifyUrl,
  'position-risk': defaultDifyUrl,
  'purchase-price': defaultDifyUrl,
  'free-order': defaultDifyUrl,
  'reverse-logistics': defaultDifyUrl,
  'dealer-store': defaultDifyUrl
}

// 计算 iframe URL
const iframeUrl = computed(() => {
  let url = ''

  if (route.query.url) {
    url = route.query.url
  } else {
    const path = route.path
    if (path) {
      const pathParts = path.split('/')
      const moduleId = pathParts[pathParts.length - 1]
      if (moduleUrls[moduleId]) {
        url = moduleUrls[moduleId]
      } else {
        url = defaultDifyUrl
      }
    } else {
      url = defaultDifyUrl
    }
  }

  if (process.env.NODE_ENV === 'development') {
    console.log('Dify iframe URL:', url)
    console.log('尝试的 URL 选项:', difyUrlOptions)
    console.warn('注意：服务器设置了 x-frame-options: DENY，iframe 可能无法嵌入')
  }

  return normalizeDifyEmbedUrl(url)
})

// iframe 加载成功
const handleLoad = () => {
  loading.value = false
  hasError.value = false
  
  // 延迟检查，因为某些情况下 iframe 可能加载了但内容被阻止
  setTimeout(() => {
    try {
      // 尝试访问 iframe 内容（可能因为跨域而失败，这是正常的）
      const iframe = iframeRef.value
      if (iframe && iframe.contentWindow) {
        // 如果能访问，说明加载成功
        console.log('iframe 加载成功')
      }
    } catch (e) {
      // 跨域访问被阻止是正常的，不一定是错误
      console.log('跨域访问被阻止（这是正常的）:', e.message)
    }
  }, 2000)
}

// iframe 加载错误
const handleError = () => {
  loading.value = false
  hasError.value = true
  errorMessage.value = '无法加载 iframe 内容。如果页面显示 "App with code ... not found"，说明需要找到正确的 app_code。app_code 通常与应用 ID 不同，需要在 dify 应用的"发布"或"分享"设置中查看。'
  ElMessage.error('加载失败：请检查 app_code 是否正确')
}

// 重试加载
const handleRetry = () => {
  loading.value = true
  hasError.value = false
  errorMessage.value = ''

  nextTick(() => {
    if (iframeRef.value) {
      iframeRef.value.src = iframeUrl.value
    }
  })
}

// 在新标签页中打开
const handleOpenInNewTab = () => {
  window.open(iframeUrl.value, '_blank')
}

// 组件挂载时设置超时检测
onMounted(() => {
  // 设置超时检测（10秒后如果还在加载，可能是被阻止了）
  setTimeout(() => {
    if (loading.value) {
      loading.value = false
      hasError.value = true
      errorMessage.value = '加载超时。目标网站可能阻止了 iframe 嵌入，或者需要额外的认证信息。'
      ElMessage.warning('加载超时，请检查网络连接或联系管理员')
    }
  }, 10000)
})
</script>

<style scoped lang="scss">
.iframe-page-container {
  height: 100%;
  width: 100%;
  display: flex;
  flex-direction: column;
  background-color: #f5f7fa;
  position: relative;
  overflow: hidden;
  // 移除 app-main 的 padding，让 iframe 占满空间
  margin: -24px;
  width: calc(100% + 48px);
  height: calc(100% + 48px);
  min-height: calc(100vh - 64px);
}

.iframe-wrapper {
  flex: 1;
  width: 100%;
  min-width: 960px; /* 过窄时 Dify 会走移动端布局，左侧历史栏会收起到菜单里 */
  overflow: hidden;
  position: relative;
  height: 100%;
  display: flex;
  flex-direction: column;
  
  &.has-error {
    display: none;
  }
}

.dify-iframe {
  width: 100%;
  height: 100%;
  flex: 1;
  border: none;
  display: block;
  // 与 Dify 嵌入建议一致，保证对话区与输入框完整可见
  min-height: 700px;
}

.loading-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background-color: rgba(255, 255, 255, 0.9);
  z-index: 10;

  .loading-icon {
    font-size: 48px;
    color: #409EFF;
    animation: rotate 1s linear infinite;
    margin-bottom: 16px;
  }

  .loading-text {
    font-size: 16px;
    color: #606266;
  }
}

@keyframes rotate {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.error-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background-color: #fff;
  padding: 40px;
  z-index: 20;
  overflow-y: auto;

  .error-icon {
    font-size: 64px;
    color: #F56C6C;
    margin-bottom: 20px;
  }

  .error-title {
    font-size: 20px;
    font-weight: 600;
    color: #303133;
    margin-bottom: 12px;
  }

  .error-message {
    font-size: 14px;
    color: #606266;
    text-align: center;
    margin-bottom: 24px;
    max-width: 600px;
    line-height: 1.6;
  }

  .error-actions {
    display: flex;
    gap: 12px;
    margin-bottom: 32px;
  }

  .error-tips {
    max-width: 700px;
    background-color: #f5f7fa;
    border-radius: 8px;
    padding: 20px;
    text-align: left;

    .tip-title {
      font-size: 14px;
      font-weight: 600;
      color: #303133;
      margin-bottom: 12px;
    }

    ul {
      margin: 0;
      padding-left: 20px;
      color: #606266;
      font-size: 13px;
      line-height: 1.8;

      li {
        margin-bottom: 8px;
      }
    }
  }
}
</style>
