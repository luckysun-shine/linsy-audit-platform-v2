<template>
  <div class="access-page">
    <header class="hero">
      <div><small>IDENTITY & ACCESS CENTER</small><h1>用户与权限管理</h1><p>统一维护平台账号、角色权限和数据可见范围，所有变更自动记录审计日志。</p></div>
      <div class="hero-actions"><button @click="loadAll"><el-icon><Refresh /></el-icon>刷新</button><button v-if="tab==='users'&&canWriteUsers" class="primary" @click="openUser()"><el-icon><Plus /></el-icon>新增用户</button><button v-else-if="tab==='roles'&&canWriteRoles" class="primary" @click="openRole()"><el-icon><Plus /></el-icon>新增角色</button></div>
    </header>

    <div v-if="previewMode" class="integration-note"><el-icon><InfoFilled /></el-icon><span><strong>当前为界面预览模式</strong> 设置 <code>VITE_AUTH_ENABLED=true</code> 并登录后，将实时读取旧 MySQL 主库中的 V2 权限数据。</span></div>

    <section class="metrics">
      <article><i class="blue"><el-icon><User /></el-icon></i><span><small>平台账号</small><b>{{ total }}</b><em>统一身份目录</em></span></article>
      <article><i class="green"><el-icon><CircleCheck /></el-icon></i><span><small>正常账号</small><b>{{ activeCount }}</b><em>当前页启用账号</em></span></article>
      <article><i class="purple"><el-icon><Key /></el-icon></i><span><small>角色</small><b>{{ roles.length }}</b><em>{{ permissions.length }} 个权限点</em></span></article>
      <article><i class="orange"><el-icon><View /></el-icon></i><span><small>数据范围</small><b>{{ scopedCount }}</b><em>已配置账号</em></span></article>
    </section>

    <nav class="tabs" aria-label="用户权限工作区">
      <button v-for="item in tabs" :key="item.key" :class="{active:tab===item.key}" @click="tab=item.key as TabKey"><el-icon><component :is="item.icon" /></el-icon>{{ item.label }}<span>{{ item.count }}</span></button>
    </nav>

    <section v-if="tab==='users'" class="workspace">
      <div class="toolbar">
        <el-input v-model="query.keyword" clearable :prefix-icon="Search" placeholder="搜索姓名或账号" style="flex: 1; min-width: 220px" @keyup.enter="loadUsers" />
        <el-select v-model="query.status" filterable clearable value-on-clear="" placeholder="全部状态" style="width: 140px" @change="loadUsers">
          <el-option value="" label="全部状态" />
          <el-option value="active" label="正常" />
          <el-option value="pending" label="待激活" />
          <el-option value="disabled" label="已停用" />
        </el-select>
        <button @click="loadUsers">查询</button><button class="ghost" @click="resetQuery">重置</button>
      </div>
      <div class="table-wrap" v-loading="loading">
        <table><thead><tr><th>用户</th><th>组织与角色</th><th>数据范围</th><th>最近登录</th><th>状态</th><th>操作</th></tr></thead>
          <tbody><tr v-for="user in users" :key="user.id">
            <td><div class="user-cell"><b>{{ user.name.slice(0,1) }}</b><span><strong>{{ user.name }}</strong><small>{{ user.username }}<template v-if="user.employeeNo"> · {{ user.employeeNo }}</template></small></span></div></td>
            <td><strong>{{ user.departmentId || '未设置部门' }}</strong><div class="tags"><span v-for="role in user.roles" :key="role.id">{{ role.name }}</span><i v-if="!user.roles.length">未分配角色</i></div></td>
            <td><strong>{{ scopeLabel(user.dataScopes) }}</strong><small>{{ user.permissions.includes('*') ? '全部功能权限' : `${user.permissions.length} 个功能权限` }}</small></td>
            <td><strong>{{ formatTime(user.lastLoginAt) }}</strong><small>{{ user.email || user.phone || '未填写联系方式' }}</small></td>
            <td><button class="status" :class="user.status" @click="toggleStatus(user)"><i></i>{{ statusLabel[user.status] }}</button></td>
            <td><div v-if="canWriteUsers" class="row-actions"><button @click="openUser(user)">编辑</button><button @click="openScope(user)">数据范围</button><button @click="resetPassword(user)">重置密码</button></div><span v-else>只读</span></td>
          </tr><tr v-if="!users.length"><td colspan="6" class="empty">暂无符合条件的账号</td></tr></tbody></table>
      </div>
      <footer class="pagination"><span>共 {{ total }} 个账号</span><button :disabled="query.page===1" @click="changePage(-1)">上一页</button><b>{{ query.page }}</b><button :disabled="query.page*query.pageSize>=total" @click="changePage(1)">下一页</button></footer>
    </section>

    <section v-else-if="tab==='roles'" class="role-layout">
      <article v-for="role in roles" :key="role.id" class="role-card">
        <header><i><el-icon><Key /></el-icon></i><span><strong>{{ role.name }}</strong><small>{{ role.code }} · {{ role.userCount }} 个账号</small></span><button v-if="canWriteRoles" @click="openRole(role)">编辑</button></header>
        <p>{{ role.description || '暂未填写角色职责说明' }}</p>
        <div class="permission-summary"><span v-if="role.permissions.includes('*')">全部平台权限</span><span v-for="code in role.permissions.filter(item=>item!=='*').slice(0,6)" :key="code">{{ permissionName(code) }}</span><em v-if="role.permissions.length>6">+{{ role.permissions.length-6 }}</em></div>
      </article>
      <div v-if="!roles.length" class="empty-card">暂无角色，请先初始化管理员或新增角色。</div>
    </section>

    <section v-else class="workspace logs-workspace">
      <header class="log-head"><div><small>AUDIT TRAIL</small><h2>操作日志</h2><p>账号、角色、数据范围及附件等敏感操作全程留痕。</p></div><button @click="loadLogs"><el-icon><Refresh /></el-icon>刷新日志</button></header>
      <div class="timeline" v-loading="loadingLogs"><article v-for="log in logs" :key="log.id"><i></i><time>{{ formatTime(log.createdAt) }}</time><div><strong>{{ actionLabel(log.action) }} · {{ resourceLabel(log.resourceType) }}</strong><p>操作人 {{ log.actorId || '系统' }}<template v-if="log.resourceId"> · 对象 {{ log.resourceId }}</template></p><small>追踪号：{{ log.traceId || '—' }}</small></div></article><div v-if="!logs.length" class="empty">暂无操作记录</div></div>
    </section>

    <div v-if="drawer" class="mask" @click.self="closeDrawer"><aside class="drawer">
      <header><div><small>{{ drawer==='scope'?'DATA SCOPE':drawer==='role'?'ROLE & PERMISSION':'USER PROFILE' }}</small><h2>{{ drawerTitle }}</h2><p>保存后将自动生成操作日志。</p></div><button @click="closeDrawer">×</button></header>
      <form v-if="drawer==='user'" @submit.prevent="saveUser">
        <div class="form-grid"><label>姓名<input v-model.trim="userForm.name" required></label><label>登录账号<input v-model.trim="userForm.username" :disabled="Boolean(editingUser)" required></label><label>员工编号<input v-model.trim="userForm.employeeNo"></label><label>所属部门<input v-model.trim="userForm.departmentId" placeholder="如：审计监察部"></label><label>邮箱<input v-model.trim="userForm.email" type="email"></label><label>手机号<input v-model.trim="userForm.phone"></label><label>账号状态<el-select v-model="userForm.status" filterable style="width:100%"><el-option label="正常" value="active" /><el-option label="待激活" value="pending" /><el-option label="已停用" value="disabled" /></el-select></label><label>{{ editingUser?'新密码（不修改请留空）':'初始密码' }}<input v-model="userForm.password" type="password" :required="!editingUser" placeholder="至少 8 位"></label></div>
        <fieldset><legend>分配角色</legend><label v-for="role in roles" :key="role.id" class="check"><input v-model="userForm.roleIds" type="checkbox" :value="role.id"><span><strong>{{ role.name }}</strong><small>{{ role.description }}</small></span></label></fieldset>
        <footer><button type="button" @click="closeDrawer">取消</button><button class="primary" :disabled="saving">{{ saving?'保存中…':'保存用户' }}</button></footer>
      </form>
      <form v-else-if="drawer==='scope'" @submit.prevent="saveScope">
        <div class="scope-user"><b>{{ editingUser?.name.slice(0,1) }}</b><span><strong>{{ editingUser?.name }}</strong><small>{{ editingUser?.username }} · {{ editingUser?.departmentId || '未设置部门' }}</small></span></div>
        <label class="block">数据范围类型<el-select v-model="scopeForm.type" filterable style="width:100%"><el-option label="全公司数据" value="all" /><el-option label="本部门及下级部门" value="department_and_children" /><el-option label="本部门" value="department" /><el-option label="仅本人负责数据" value="self" /><el-option label="自定义组织范围" value="custom" /></el-select></label>
        <label v-if="scopeForm.type==='custom'||scopeForm.type==='department'" class="block">范围值<input v-model.trim="scopeForm.value" placeholder="填写部门编码，多个值用逗号分隔"></label>
        <div class="scope-tip"><el-icon><InfoFilled /></el-icon>数据范围最终将在业务查询层强制生效，前端筛选不能扩大该范围。</div>
        <footer><button type="button" @click="closeDrawer">取消</button><button class="primary" :disabled="saving">保存数据范围</button></footer>
      </form>
      <form v-else @submit.prevent="saveRole">
        <label class="block">角色名称<input v-model.trim="roleForm.name" required></label><label class="block">角色编码<input v-model.trim="roleForm.code" :disabled="Boolean(editingRole)" required placeholder="如 audit_manager"></label><label class="block">职责说明<textarea v-model.trim="roleForm.description" rows="3"></textarea></label>
        <fieldset><legend>功能权限</legend><div v-for="group in permissionGroups" :key="group.module" class="permission-group"><strong>{{ group.module }}</strong><label v-for="permission in group.items" :key="permission.code" class="check"><input v-model="roleForm.permissions" type="checkbox" :value="permission.code"><span><b>{{ permission.name }}</b><small>{{ permission.code }}</small></span></label></div></fieldset>
        <footer><button type="button" @click="closeDrawer">取消</button><button class="primary" :disabled="saving">保存角色</button></footer>
      </form>
    </aside></div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CircleCheck, Document, InfoFilled, Key, Lock, Plus, Refresh, Search, User, View } from '@element-plus/icons-vue'
import { accessRepository, type DataScopeItem, type OperationLogItem, type PermissionItem, type RoleItem, type UserItem, type UserPayload } from '@/api/system'
import { authStore } from '@/stores/auth'

type TabKey='users'|'roles'|'logs'; type Drawer='user'|'scope'|'role'|''
const previewMode=import.meta.env.VITE_AUTH_ENABLED!=='true', tab=ref<TabKey>('users'), drawer=ref<Drawer>(''), loading=ref(false), loadingLogs=ref(false), saving=ref(false)
const canWriteUsers=computed(()=>previewMode||authStore.can('system:user:write')), canRoles=computed(()=>previewMode||authStore.can('system:role:read')), canWriteRoles=computed(()=>previewMode||authStore.can('system:role:write')), canLogs=computed(()=>previewMode||authStore.can('system:log:read'))
const users=ref<UserItem[]>([]), roles=ref<RoleItem[]>([]), permissions=ref<PermissionItem[]>([]), logs=ref<OperationLogItem[]>([]), total=ref(0)
const editingUser=ref<UserItem|null>(null), editingRole=ref<RoleItem|null>(null)
const query=reactive({page:1,pageSize:20,keyword:'',status:''})
const emptyUser=():UserPayload=>({username:'',password:'',name:'',employeeNo:'',email:'',phone:'',departmentId:'',status:'active',roleIds:[]})
const userForm=reactive<UserPayload>(emptyUser()), scopeForm=reactive<DataScopeItem>({type:'self',value:''}), roleForm=reactive({code:'',name:'',description:'',permissions:[] as string[]})
const statusLabel={active:'正常',pending:'待激活',disabled:'已停用'} as const
const demoUsers:UserItem[]=[{id:'preview-1',username:'lin.zhiyuan',name:'林智远',departmentId:'审计监察部',status:'active',roles:[{id:'r1',code:'platform_admin',name:'平台管理员',permissions:['*'],userCount:1}],permissions:['*'],dataScopes:[{type:'all'}],lastLoginAt:new Date().toISOString(),email:'lin@example.com'},{id:'preview-2',username:'audit.user',name:'审计人员',departmentId:'审计监察部',status:'active',roles:[{id:'r2',code:'auditor',name:'审计人员',permissions:['audit:project:read'],userCount:8}],permissions:['audit:project:read'],dataScopes:[{type:'self'}]}]
const demoRoles:RoleItem[]=[...demoUsers.flatMap(user=>user.roles)]
const demoPermissions:PermissionItem[]=[{id:'p0',code:'*',name:'全部权限',module:'系统管理'},{id:'p1',code:'system:user:read',name:'查看用户',module:'系统管理'},{id:'p2',code:'system:user:write',name:'维护用户',module:'系统管理'}]
const activeCount=computed(()=>users.value.filter(item=>item.status==='active').length), scopedCount=computed(()=>users.value.filter(item=>item.dataScopes.length).length)
const tabs=computed(()=>[{key:'users',label:'账户清单',icon:User,count:total.value,show:true},{key:'roles',label:'角色与权限',icon:Lock,count:roles.value.length,show:canRoles.value},{key:'logs',label:'操作日志',icon:Document,count:logs.value.length,show:canLogs.value}].filter(item=>item.show))
const drawerTitle=computed(()=>drawer.value==='scope'?`配置 ${editingUser.value?.name||''} 的数据范围`:drawer.value==='role'?(editingRole.value?'编辑角色':'新增角色'):(editingUser.value?'编辑用户':'新增用户'))
const permissionGroups=computed(()=>Object.entries(permissions.value.reduce<Record<string,PermissionItem[]>>((map,item)=>{(map[item.module]??=[]).push(item);return map},{})).map(([module,items])=>({module,items})))

onMounted(loadAll)
async function loadAll(){ if(previewMode){users.value=demoUsers;roles.value=demoRoles;permissions.value=demoPermissions;total.value=users.value.length;return} const tasks=[loadUsers()];if(canRoles.value)tasks.push(loadRoles(),loadPermissions());if(canLogs.value)tasks.push(loadLogs());await Promise.all(tasks) }
async function loadUsers(){if(previewMode)return;loading.value=true;try{const {data}=await accessRepository.users(query);users.value=data.items;total.value=data.total}finally{loading.value=false}}
async function loadRoles(){if(previewMode)return;roles.value=(await accessRepository.roles()).data}
async function loadPermissions(){if(previewMode)return;permissions.value=(await accessRepository.permissions()).data}
async function loadLogs(){if(previewMode)return;loadingLogs.value=true;try{logs.value=(await accessRepository.logs({page:1,pageSize:50})).data.items}finally{loadingLogs.value=false}}
function resetQuery(){query.page=1;query.keyword='';query.status='';loadUsers()} function changePage(delta:number){query.page+=delta;loadUsers()}
function openUser(user?:UserItem){editingUser.value=user||null;Object.assign(userForm,emptyUser(),user?{...user,password:'',roleIds:user.roles.map(role=>role.id)}:{});drawer.value='user'}
function openScope(user:UserItem){editingUser.value=user;Object.assign(scopeForm,user.dataScopes[0]||{type:'self',value:''});drawer.value='scope'}
function openRole(role?:RoleItem){editingRole.value=role||null;Object.assign(roleForm,{code:role?.code||'',name:role?.name||'',description:role?.description||'',permissions:[...(role?.permissions||[])]});drawer.value='role'}
function closeDrawer(){drawer.value='';editingUser.value=null;editingRole.value=null}
async function saveUser(){if(previewMode)return ElMessage.info('预览模式不会写入数据库');saving.value=true;try{const payload={...userForm};if(!payload.password)delete payload.password;editingUser.value?await accessRepository.updateUser(editingUser.value.id,payload):await accessRepository.createUser(payload);ElMessage.success('用户已保存');closeDrawer();await loadUsers()}finally{saving.value=false}}
async function saveScope(){if(!editingUser.value)return;if(previewMode)return ElMessage.info('预览模式不会写入数据库');saving.value=true;try{await accessRepository.replaceScopes(editingUser.value.id,[{type:scopeForm.type,value:scopeForm.value||undefined}]);ElMessage.success('数据范围已保存');closeDrawer();await loadUsers()}finally{saving.value=false}}
async function saveRole(){if(previewMode)return ElMessage.info('预览模式不会写入数据库');saving.value=true;try{const payload={name:roleForm.name,description:roleForm.description,permissions:roleForm.permissions};editingRole.value?await accessRepository.updateRole(editingRole.value.id,payload):await accessRepository.createRole({...payload,code:roleForm.code});ElMessage.success('角色已保存');closeDrawer();await loadRoles()}finally{saving.value=false}}
async function toggleStatus(user:UserItem){const next=user.status==='active'?'disabled':'active';if(previewMode){user.status=next;return}await ElMessageBox.confirm(`确认将“${user.name}”设为${statusLabel[next]}？`,'账号状态确认');await accessRepository.updateUser(user.id,{status:next});ElMessage.success('账号状态已更新');await loadUsers()}
async function resetPassword(user:UserItem){openUser(user);userForm.password='';ElMessage.info('请在编辑抽屉中输入新的临时密码')}
function scopeLabel(scopes:DataScopeItem[]){const item=scopes[0];return !item?'未配置':({all:'全公司数据',department_and_children:'本部门及下级',department:'本部门',self:'本人负责数据',custom:'自定义范围'} as Record<string,string>)[item.type]||item.type}
function formatTime(value?:string){return value?new Intl.DateTimeFormat('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}).format(new Date(value)):'从未登录'}
function permissionName(code:string){return permissions.value.find(item=>item.code===code)?.name||code} function actionLabel(value:string){return ({login:'登录',logout:'退出',create:'新增',update:'修改',replace:'替换',upload:'上传',delete:'删除',cancel:'取消'} as Record<string,string>)[value]||value} function resourceLabel(value:string){return ({user:'用户',role:'角色',data_scope:'数据范围',session:'会话',attachment:'附件',async_task:'异步任务'} as Record<string,string>)[value]||value}
</script>

<style scoped>
.access-page{padding:30px;min-height:100%;color:#173f49}.hero{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;padding:25px 28px;border-radius:20px;background:linear-gradient(120deg,#f7fffd,#e5f8f4 58%,#d7f2ee)}.hero small,.log-head small{color:#008f7d;font-weight:800;letter-spacing:.14em}.hero h1{margin:8px 0 6px;color:#004b60;font-size:30px}.hero p,.log-head p{margin:0;color:#648087}.hero-actions,.row-actions{display:flex;gap:8px}.hero button,.toolbar button,.log-head button,.drawer footer button{display:inline-flex;align-items:center;gap:6px;padding:10px 14px;border:1px solid #cfe2df;border-radius:9px;background:white;color:#195665}.primary{border-color:#00586d!important;background:#00586d!important;color:white!important}.integration-note{display:flex;gap:10px;margin-top:14px;padding:12px 16px;border:1px solid #bce7dc;border-radius:12px;color:#32636a;background:#edfbf7}.integration-note code{padding:2px 5px;border-radius:4px;background:white}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:13px;margin:15px 0}.metrics article{display:flex;align-items:center;gap:13px;padding:18px;border:1px solid #e3eeec;border-radius:15px;background:white}.metrics article>i{width:42px;height:42px;display:grid;place-items:center;border-radius:12px;font-size:19px}.metrics .blue{color:#277a97;background:#e8f3f6}.metrics .green{color:#008b75;background:#e2f8f2}.metrics .purple{color:#6d5da8;background:#eeeafb}.metrics .orange{color:#b87521;background:#fff0dd}.metrics small,.metrics b,.metrics em{display:block}.metrics b{margin:3px 0;font-size:24px}.metrics em{color:#8a9fa3;font-size:11px;font-style:normal}.tabs{display:flex;gap:4px;padding:5px;border:1px solid #e1ebe9;border-radius:12px;background:white}.tabs button{display:flex;align-items:center;gap:7px;padding:10px 14px;border:0;border-radius:8px;color:#657e83;background:transparent}.tabs button.active{color:#00586d;font-weight:700;background:#e6f7f3}.tabs span{min-width:20px;padding:2px 5px;border-radius:9px;font-size:10px;background:#edf3f2}.workspace,.role-card,.empty-card{margin-top:13px;border:1px solid #e1ebe9;border-radius:15px;background:white}.toolbar{display:flex;gap:8px;padding:14px;border-bottom:1px solid #edf2f1}.toolbar .search{min-width:260px;display:flex;align-items:center;gap:8px;flex:1;padding:0 11px;border:1px solid #d8e6e3;border-radius:9px}.toolbar input{width:100%;border:0;outline:0}.toolbar select,.block select,.form-grid select{padding:9px;border:1px solid #d8e6e3;border-radius:9px;background:white}.toolbar .ghost{background:#f5f9f8}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;min-width:960px}th{padding:12px 14px;color:#769095;font-size:11px;text-align:left;background:#f6faf9}td{padding:14px;border-top:1px solid #edf2f1;font-size:12px}td>strong,td>small{display:block}td>small{margin-top:4px;color:#8ca0a3}.user-cell{display:flex;align-items:center;gap:10px}.user-cell>b,.scope-user>b{width:35px;height:35px;display:grid;place-items:center;border-radius:11px;color:white;background:linear-gradient(145deg,#00586d,#00a991)}.user-cell strong,.user-cell small{display:block}.user-cell small{margin-top:3px;color:#8ca0a3}.tags{display:flex;flex-wrap:wrap;gap:4px;margin-top:5px}.tags span,.permission-summary span{padding:4px 6px;border-radius:6px;color:#226673;font-size:10px;background:#eaf6f3}.tags i{color:#9aabad;font-style:normal}.status{display:flex;align-items:center;gap:5px;padding:5px 8px;border:0;border-radius:7px}.status i{width:6px;height:6px;border-radius:50%;background:currentColor}.status.active{color:#078874;background:#e4f8f2}.status.pending{color:#b57924;background:#fff1df}.status.disabled{color:#7e9093;background:#edf2f1}.row-actions button{padding:4px;border:0;color:#007282;background:transparent}.empty{padding:40px!important;text-align:center;color:#8da0a3}.pagination{display:flex;align-items:center;justify-content:flex-end;gap:8px;padding:12px 14px;border-top:1px solid #edf2f1}.pagination span{margin-right:auto}.pagination button{padding:6px 9px;border:1px solid #d8e6e3;border-radius:7px;background:white}.role-layout{display:grid;grid-template-columns:repeat(3,1fr);gap:13px}.role-card{padding:18px}.role-card header{display:flex;align-items:center;gap:10px}.role-card header>i{width:40px;height:40px;display:grid;place-items:center;border-radius:11px;color:#00586d;background:#e3f6f1}.role-card header span{flex:1}.role-card strong,.role-card small{display:block}.role-card small{margin-top:3px;color:#8ca0a3}.role-card header button{border:0;color:#007282;background:transparent}.role-card p{min-height:36px;color:#668086}.permission-summary{display:flex;flex-wrap:wrap;gap:5px}.permission-summary em{padding:4px;color:#7b8f92;font-size:10px}.empty-card{padding:50px;text-align:center;color:#8ca0a3}.logs-workspace{padding:20px}.log-head{display:flex;justify-content:space-between}.log-head h2{margin:6px 0}.timeline{margin-top:18px}.timeline article{display:grid;grid-template-columns:10px 110px 1fr;gap:12px;padding:13px 0;border-top:1px solid #edf2f1}.timeline article>i{width:8px;height:8px;margin-top:5px;border-radius:50%;background:#13b99d}.timeline time,.timeline p,.timeline small{color:#7e9397;font-size:11px}.timeline p{margin:4px 0}.mask{position:fixed;inset:0;z-index:1000;background:rgba(0,45,55,.3);backdrop-filter:blur(3px)}.drawer{position:absolute;top:0;right:0;width:min(580px,95vw);height:100%;overflow:auto;background:white;box-shadow:-20px 0 60px rgba(0,50,60,.16)}.drawer>header{display:flex;justify-content:space-between;padding:24px;border-bottom:1px solid #e8efee}.drawer>header small{color:#00a991;font-weight:800;letter-spacing:.12em}.drawer h2{margin:6px 0}.drawer header p{margin:0;color:#82979a}.drawer header>button{border:0;font-size:25px;background:transparent}.drawer form{padding:22px}.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:15px}.drawer label{font-size:12px;font-weight:700}.drawer input,.drawer textarea,.drawer select{width:100%;box-sizing:border-box;margin-top:6px;padding:10px;border:1px solid #d7e5e2;border-radius:8px;outline:0}.drawer fieldset{margin-top:20px;padding:15px;border:1px solid #dfe9e7;border-radius:10px}.drawer legend{padding:0 6px;font-weight:700}.check{display:flex!important;align-items:flex-start;gap:9px;margin:9px 0}.check input{width:auto;margin:2px 0}.check span{font-weight:400}.check strong,.check small,.check b{display:block}.check small{margin-top:2px;color:#8da0a3}.drawer footer{display:flex;justify-content:flex-end;gap:8px;margin-top:22px;padding-top:16px;border-top:1px solid #edf2f1}.block{display:block;margin-bottom:16px}.scope-user{display:flex;align-items:center;gap:11px;margin-bottom:22px;padding:13px;border-radius:11px;background:#eff8f6}.scope-user strong,.scope-user small{display:block}.scope-user small{margin-top:4px;color:#809497}.scope-tip{display:flex;gap:8px;padding:12px;border-radius:9px;color:#3d7077;background:#eaf8f4}.permission-group{padding:10px 0;border-bottom:1px solid #edf2f1}@media(max-width:1100px){.metrics{grid-template-columns:repeat(2,1fr)}.role-layout{grid-template-columns:repeat(2,1fr)}}@media(max-width:700px){.access-page{padding:16px}.hero{align-items:flex-start;flex-direction:column}.metrics{grid-template-columns:1fr 1fr}.tabs{overflow:auto}.toolbar{align-items:stretch;flex-direction:column}.toolbar .search{min-width:0;min-height:38px}.role-layout{grid-template-columns:1fr}.form-grid{grid-template-columns:1fr}}
</style>
