"""ODS 底表字段映射配置"""

ODS_TABLE = 'fact_ofl_shop_cmptv_store_d'
ODS_DATABASE = 'ods_bi'

# ODS 原始列 -> 内部统一字段
ODS_FIELD_MAP = {
    'province': 'PROVINCE',
    'city': 'CITY',
    'district': 'DISTRICT',
    'shop_name': 'SHOP_NAME',
    'address': 'ADDRESS',
    'longitude': 'LONGITUDE',
    'latitude': 'LATITUDE',
    'cmptv_store_type': 'CMPTV_STORE_TYPE',
    'cmptv_store': 'CMPTV_STORE',
    'cmptv_address': 'CMPTV_ADDRESS',
    'cmptv_province': 'CMPTV_PROVINCE',
    'cmptv_city': 'CMPTV_CITY',
    'cmptv_district': 'CMPTV_DISTRICT',
    'cmptv_longitude': 'CMPTV_LONGITUDE',
    'cmptv_latitude': 'CMPTV_LATITUDE',
    'distance': 'DISTANCE',
    'distance_range': 'DISTANCE_RANGE',
    'load_time': 'LOAD_TIME',
    'store_type_dz': 'STORE_TYPE_DZ',
    'bu_name_code': 'BU_NAME_CODE',
    'parent_shop_name': 'PARENT_SHOP_NAME',
}
