{# Unix seconds -> local wall-clock timestamp in the agency time zone. #}
{% macro local_time(col) -%}
    timezone('{{ var("timezone") }}', to_timestamp({{ col }}))
{%- endmacro %}
