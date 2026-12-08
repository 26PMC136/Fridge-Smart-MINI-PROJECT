from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0008_alter_orderitem_product'),
    ]

    operations = [
        migrations.AddField(
            model_name='supportticket',
            name='warranty_decision',
            field=models.CharField(
                choices=[('Pending', 'Pending Review'), ('Approved', 'Approved'), ('Rejected', 'Rejected')],
                default='Pending',
                help_text='Claim decision for warranty service requests.',
                max_length=12,
            ),
        ),
    ]
