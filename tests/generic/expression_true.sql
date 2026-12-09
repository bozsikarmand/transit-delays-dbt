{# Every row must satisfy the SQL expression. #}
{% test expression_true(model, expression) %}
select * from {{ model }} where not ({{ expression }})
{% endtest %}
