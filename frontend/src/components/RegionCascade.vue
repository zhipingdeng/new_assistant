<template>
  <div class="region-cascade">
    <select v-model="province" @change="onProvinceChange">
      <option value="">请选择省份</option>
      <option v-for="p in provinces" :key="p" :value="p">{{ p }}</option>
    </select>
    <select v-model="city" @change="onCityChange" :disabled="!province">
      <option value="">请选择城市</option>
      <option v-for="c in cities" :key="c" :value="c">{{ c }}</option>
    </select>
    <select v-model="district" :disabled="!city" @change="onDistrictChange">
      <option value="">请选择区县</option>
      <option v-for="d in districts" :key="d" :value="d">{{ d }}</option>
    </select>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import client from '../api/client'

const emit = defineEmits<{
  change: [region: { province: string; city: string; district: string }]
}>()

const provinces = ref<string[]>([])
const cities = ref<string[]>([])
const districts = ref<string[]>([])
const province = ref('')
const city = ref('')
const district = ref('')

onMounted(async () => {
  const res = await client.get('/v1/regions/provinces')
  provinces.value = res.data.provinces
})

async function onProvinceChange() {
  city.value = ''
  district.value = ''
  if (!province.value) return
  const res = await client.get('/v1/regions/cities', { params: { province: province.value } })
  cities.value = res.data.cities
}

async function onCityChange() {
  district.value = ''
  if (!city.value) return
  const res = await client.get('/v1/regions/districts', {
    params: { province: province.value, city: city.value },
  })
  districts.value = res.data.districts
}

function onDistrictChange() {
  if (province.value && city.value && district.value) {
    emit('change', { province: province.value, city: city.value, district: district.value })
  }
}
</script>
