<template><label :class="{wide}"><span>{{ label }}</span><slot /></label></template>
<script setup lang="ts">
defineProps<{label:string;wide?:boolean}>()
</script>
<style scoped>
label>span{display:block;margin-bottom:6px;color:var(--color-text-secondary);font-size:12px}.wide{grid-column:1/-1}:deep(input),:deep(select),:deep(textarea){width:100%;padding:10px;border:1px solid var(--color-border);border-radius:9px;font:inherit;background:white}:deep(textarea){resize:vertical}:deep(small){float:right;color:var(--color-text-tertiary)}
</style>
