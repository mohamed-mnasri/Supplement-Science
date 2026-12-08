-- Differences between consecutive labels of the same product (architecture 4.3, Feature 9).
-- Every row starts as 'detected'. Only a human-confirmed change may be shown as a change, and
-- the UI says "label captured by NIH on [date]", never "reformulated on [date]".
-- Package-size siblings are sold at the same time, so differences between them may be variants
-- rather than reformulations; that is one reason confirmation is required.
with pairs as (
    select
        s.product_id,
        prev.dsld_id as from_dsld_id,
        s.dsld_id as to_dsld_id
    from {{ ref('int_label_sequence') }} as s
    inner join {{ ref('int_label_sequence') }} as prev
        on prev.product_id = s.product_id and prev.inferred_sequence = s.inferred_sequence - 1
),

ingredients as (
    -- Top-level lines of current label versions, by normalised name.
    select
        lv.dsld_id,
        -- Shortlisted ingredients compare by ingredient and form ("Creapure" = creatine
        -- monohydrate); other lines by their cleaned name.
        coalesce(
            li.ingredient || ':' || coalesce(li.form, ''),
            lower(regexp_replace(li.ingredient_name, '\s+', ' ', 'g'))
        ) as name_key,
        max(li.ingredient_name) as ingredient_name,
        max(li.form) as form,
        sum(li.amount_mg) as amount_mg
    from {{ ref('label_ingredient') }} as li
    inner join {{ ref('label_version') }} as lv
        on lv.label_version_id = li.label_version_id and lv.is_current
    where li.nested_order is null
      and li.unit_kind not in ('energy', 'missing')  -- calories are not formulation
    group by lv.dsld_id, 2
),

ingredient_changes as (
    select
        p.product_id,
        p.from_dsld_id,
        p.to_dsld_id,
        case
            when x.old_key is null then 'ingredient_added'
            when x.new_key is null then 'ingredient_removed'
            when x.old_form is distinct from x.new_form then 'form'
            else 'amount'
        end as change_type,
        x.subject,
        case when x.old_key is not null
            then concat_ws(' ', x.old_form, x.old_mg::text || ' mg') end as old_value,
        case when x.new_key is not null
            then concat_ws(' ', x.new_form, x.new_mg::text || ' mg') end as new_value
    from pairs as p
    cross join lateral (
        select
            a.name_key as old_key,
            b.name_key as new_key,
            coalesce(b.ingredient_name, a.ingredient_name) as subject,
            a.form as old_form,
            b.form as new_form,
            a.amount_mg as old_mg,
            b.amount_mg as new_mg
        from (select * from ingredients where dsld_id = p.from_dsld_id) as a
        full join (select * from ingredients where dsld_id = p.to_dsld_id) as b
            on b.name_key = a.name_key
    ) as x
    where x.old_key is null
       or x.new_key is null
       or x.old_form is distinct from x.new_form
       or x.old_mg is distinct from x.new_mg
),
serving_changes as (
    select
        p.product_id,
        p.from_dsld_id,
        p.to_dsld_id,
        'serving' as change_type,
        'serving size' as subject,
        concat_ws(' ', a.serving_quantity::text, a.serving_unit) as old_value,
        concat_ws(' ', b.serving_quantity::text, b.serving_unit) as new_value
    from pairs as p
    inner join {{ ref('label_version') }} as a on a.dsld_id = p.from_dsld_id and a.is_current
    inner join {{ ref('label_version') }} as b on b.dsld_id = p.to_dsld_id and b.is_current
    where a.serving_quantity is distinct from b.serving_quantity
       or a.serving_unit is distinct from b.serving_unit
)

select
    md5(concat_ws('|', product_id, from_dsld_id, to_dsld_id, change_type, subject))
        as formulation_change_id,
    product_id,
    from_dsld_id,
    to_dsld_id,
    change_type,
    subject,
    old_value,
    new_value,
    'detected' as status
from (
    select * from ingredient_changes
    union all
    select * from serving_changes
) as changes
