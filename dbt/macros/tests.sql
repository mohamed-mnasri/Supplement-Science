{# Generic tests written here instead of installing the dbt_utils package. A test passes when
   its query returns no rows. #}

{% test value_in_range(model, column_name, min_value, max_value) %}
select * from {{ model }}
where {{ column_name }} is not null
  and ({{ column_name }} < {{ min_value }} or {{ column_name }} > {{ max_value }})
{% endtest %}

{% test one_current_version_per_label(model) %}
select dsld_id from {{ model }}
group by dsld_id
having count(*) filter (where is_current) <> 1
{% endtest %}
