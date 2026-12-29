from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0003_maintenancesite_favicon_maintenancesite_logo'),
    ]

    operations = [
        migrations.CreateModel(
            name='SiteAccessLog',
            fields=[
                (
                    'id',
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name='ID',
                    ),
                ),
                ('domain', models.CharField(max_length=255)),
                ('path', models.CharField(max_length=512)),
                ('method', models.CharField(max_length=10)),
                ('status_code', models.PositiveSmallIntegerField()),
                ('ip_address', models.CharField(blank=True, max_length=45)),
                ('user_agent', models.CharField(blank=True, max_length=512)),
                ('accessed_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    'site',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='access_logs',
                        to='pages.maintenancesite',
                    ),
                ),
            ],
            options={
                'verbose_name': 'Log Akses Situs',
                'verbose_name_plural': 'Log Akses Situs',
                'ordering': ['-accessed_at'],
            },
        ),
        migrations.AddIndex(
            model_name='siteaccesslog',
            index=models.Index(
                fields=['site', '-accessed_at'],
                name='pages_access_site_time_idx',
            ),
        ),
        migrations.AddIndex(
            model_name='siteaccesslog',
            index=models.Index(
                fields=['domain', '-accessed_at'],
                name='pages_access_domain_time_idx',
            ),
        ),
    ]
