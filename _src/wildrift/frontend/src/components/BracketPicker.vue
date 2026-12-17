<script setup>
// Rank bracket of the official Tencent stats; shared by every page (store.bracket, kept in localStorage).
import { bracket } from '../store'
import { t } from '../i18n'
</script>

<template>
  <div class="flex gap-1 rounded-xl bg-ink-900/70 p-1 backdrop-blur" :title="t('bracket')">
    <button v-for="b in ['1', '2', '3', '4']" :key="b" @click="bracket = b"
      class="whitespace-nowrap rounded-lg px-2.5 py-1 text-xs font-semibold transition"
      :class="bracket === b ? 'bg-gold-500/15 text-gold-300' : 'text-mist-400 hover:text-mist-100'">{{ t('br' + b) }}</button>
  </div>
</template>
